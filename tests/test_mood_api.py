import http.client
import json
import threading
import unittest
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer

from collector.mood_api import allowed_origins, make_handler, mood_entry


ORIGIN = "http://localhost:3000"


class MoodEntryTests(unittest.TestCase):
    def test_valid_score_builds_utc_row(self):
        row = mood_entry({"score": 4}, now=datetime(2026, 12, 13, 9, 30, tzinfo=timezone.utc))
        self.assertEqual(row["score"], 4)
        self.assertEqual(row["dataset_kind"], "personal")
        self.assertEqual(row["logged_at_utc"], "2026-12-13T09:30:00+00:00")
        self.assertEqual(len(row["entry_id"]), 36)

    def test_rejects_out_of_range_and_non_integer_scores(self):
        for bad in ({"score": 0}, {"score": 6}, {"score": 3.5}, {"score": "4"}, {"score": True}, {}, [], None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                mood_entry(bad)

    def test_rejects_unknown_dataset(self):
        with self.assertRaises(ValueError):
            mood_entry({"score": 3, "dataset_kind": "other"})

    def test_origin_list_defaults_to_local_grafana(self):
        self.assertIn(ORIGIN, allowed_origins(None))
        self.assertEqual(allowed_origins("http://a:1/, http://b:2"), frozenset({"http://a:1", "http://b:2"}))


class MoodServerTests(unittest.TestCase):
    def setUp(self):
        self.saved = []
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(frozenset({ORIGIN}), self.saved.append))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        data = response.read()
        conn.close()
        return response, data

    def test_post_from_grafana_origin_is_saved(self):
        response, data = self.request(
            "POST", "/mood", json.dumps({"score": 5}), {"Origin": ORIGIN, "Content-Type": "application/json"}
        )
        self.assertEqual(response.status, 201)
        self.assertEqual(response.getheader("Access-Control-Allow-Origin"), ORIGIN)
        self.assertEqual(json.loads(data)["label"], "Süper")
        self.assertEqual([row["score"] for row in self.saved], [5])

    def test_other_origins_cannot_write(self):
        for origin in ("https://evil.example", None):
            headers = {"Content-Type": "application/json"}
            if origin:
                headers["Origin"] = origin
            response, _ = self.request("POST", "/mood", json.dumps({"score": 1}), headers)
            self.assertEqual(response.status, 403)
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
        self.assertEqual(self.saved, [])

    def test_form_posts_and_bad_scores_are_rejected(self):
        response, _ = self.request("POST", "/mood", "score=3", {"Origin": ORIGIN, "Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(response.status, 415)
        response, _ = self.request("POST", "/mood", json.dumps({"score": 9}), {"Origin": ORIGIN, "Content-Type": "application/json"})
        self.assertEqual(response.status, 400)
        self.assertEqual(self.saved, [])

    def test_preflight_allows_json_post(self):
        response, _ = self.request("OPTIONS", "/mood", headers={"Origin": ORIGIN, "Access-Control-Request-Method": "POST"})
        self.assertEqual(response.status, 204)
        self.assertEqual(response.getheader("Access-Control-Allow-Methods"), "POST")

    def test_database_failure_is_reported_without_details(self):
        def broken(_row):
            raise RuntimeError("password=secret host=db")

        self.server.RequestHandlerClass = make_handler(frozenset({ORIGIN}), broken)
        response, data = self.request("POST", "/mood", json.dumps({"score": 2}), {"Origin": ORIGIN, "Content-Type": "application/json"})
        self.assertEqual(response.status, 503)
        self.assertNotIn(b"secret", data)


if __name__ == "__main__":
    unittest.main()
