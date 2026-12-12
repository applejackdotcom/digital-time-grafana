import unittest
from urllib.error import HTTPError
from io import BytesIO

from collector.http import request_form_json, request_json


class FakeResponse:
    headers = {}

    def __init__(self, payload):
        import json

        self.body = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.body


class HttpRetryTests(unittest.TestCase):
    def test_form_request_encodes_body_and_does_not_put_credentials_in_url(self):
        captured = []

        def opener(request, timeout):
            captured.append(request)
            return FakeResponse({"access_token": "fake-access"})

        result = request_form_json(
            "https://example.invalid/token",
            {"grant_type": "refresh_token", "refresh_token": "fake refresh"},
            opener=opener,
        )

        self.assertEqual(result["access_token"], "fake-access")
        self.assertEqual(captured[0].full_url, "https://example.invalid/token")
        self.assertIn(b"refresh_token=fake+refresh", captured[0].data)
        self.assertEqual(captured[0].get_header("Content-type"), "application/x-www-form-urlencoded")

    def test_retries_temporary_server_error_with_bounded_backoff(self):
        calls = []

        def opener(request, timeout):
            calls.append(timeout)
            if len(calls) == 1:
                raise HTTPError(request.full_url, 503, "busy", {}, BytesIO(b""))
            return FakeResponse({"ok": True})

        delays = []
        result = request_json(
            "https://example.invalid/health",
            opener=opener,
            sleep=delays.append,
            max_attempts=2,
        )
        self.assertEqual(result, {"ok": True})
        self.assertEqual(len(calls), 2)
        self.assertEqual(delays, [0.5])

    def test_rate_limited_source_can_require_a_minimum_retry_delay(self):
        calls = []

        def opener(request, timeout):
            calls.append(timeout)
            if len(calls) < 3:
                raise HTTPError(request.full_url, 503, "busy", {}, BytesIO(b""))
            return FakeResponse({"ok": True})

        delays = []
        result = request_json(
            "https://example.invalid/rate",
            opener=opener,
            sleep=delays.append,
            max_attempts=3,
            retry_floor_seconds=1.0,
        )
        self.assertEqual(result, {"ok": True})
        self.assertEqual(delays, [1.0, 1.0])

    def test_retries_explicit_rate_limit_and_closes_error_response(self):
        calls = []

        def opener(request, timeout):
            calls.append(1)
            if len(calls) == 1:
                error = HTTPError(request.full_url, 429, "slow down", {"Retry-After": "2"}, BytesIO(b""))
                raise error
            return FakeResponse({"ok": True})

        delays = []
        self.assertEqual(
            request_json("https://example.invalid/rate", opener=opener, sleep=delays.append),
            {"ok": True},
        )
        self.assertEqual(len(calls), 2)
        self.assertEqual(delays, [2.0])


if __name__ == "__main__":
    unittest.main()
