import json
import unittest

from collector.openrouter import fetch_analytics_meta, query_analytics


class FakeResponse:
    headers = {}

    def __init__(self, payload):
        self.body = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.body


class OpenRouterAdapterTests(unittest.TestCase):
    def test_query_uses_management_key_header_and_explicit_time_range(self):
        captured = {}

        def opener(request, timeout):
            captured["url"] = request.full_url
            captured["headers"] = dict(request.header_items())
            captured["body"] = json.loads(request.data)
            return FakeResponse({"data": {"rows": []}})

        result = query_analytics(
            "management-secret",
            {
                "metrics": ["tokens_total"],
                "dimensions": ["model"],
                "granularity": "day",
                "time_range": {
                    "start": "2026-12-01T00:00:00Z",
                    "end": "2026-12-07T00:00:00Z",
                },
            },
            opener=opener,
            sleep=lambda _: None,
        )
        self.assertEqual(result, {"data": {"rows": []}})
        self.assertEqual(captured["url"], "https://openrouter.ai/api/v1/analytics/query")
        self.assertNotIn("management-secret", captured["url"])
        self.assertEqual(captured["body"]["metrics"], ["tokens_total"])
        self.assertEqual(captured["headers"]["Authorization"], "Bearer management-secret")

    def test_requires_management_key_and_metric_list_before_network_call(self):
        calls = []
        with self.assertRaises(ValueError):
            query_analytics("", {"metrics": ["request_count"]}, opener=lambda *a, **k: calls.append(a))
        with self.assertRaises(ValueError):
            query_analytics("key", {"dimensions": ["model"]}, opener=lambda *a, **k: calls.append(a))
        self.assertEqual(calls, [])

    def test_metadata_endpoint_is_read_only(self):
        captured = {}

        def opener(request, timeout):
            captured["method"] = request.get_method()
            captured["url"] = request.full_url
            return FakeResponse({"data": {"metrics": []}})

        fetch_analytics_meta("management-secret", opener=opener, sleep=lambda _: None)
        self.assertEqual(captured["method"], "GET")
        self.assertEqual(captured["url"], "https://openrouter.ai/api/v1/analytics/meta")


if __name__ == "__main__":
    unittest.main()
