import unittest

from collector.normalize import normalize_ai_usage, normalize_screen_time


class NormalizationTests(unittest.TestCase):
    def test_ai_usage_keeps_missing_tokens_null_and_discards_prompt_text(self):
        row = normalize_ai_usage(
            {
                "id": "request-1",
                "timestamp": "2026-12-01T12:00:00Z",
                "model": "provider/model-x",
                "input_tokens": None,
                "output_tokens": 50,
                "prompt": "private prompt",
                "response": "private response",
            },
            provider="OpenRouter",
            source_method="api",
        )

        self.assertEqual(row["occurred_at_utc"], "2026-12-01T12:00:00+00:00")
        self.assertIsNone(row["input_tokens"])
        self.assertEqual(row["output_tokens"], 50)
        self.assertIsNone(row["total_tokens"])
        self.assertEqual(row["source_method"], "api")
        self.assertNotIn("private prompt", repr(row))
        self.assertNotIn("private response", repr(row))

    def test_ai_total_is_derived_only_when_both_token_counts_are_known(self):
        row = normalize_ai_usage(
            {
                "id": "request-2",
                "timestamp": "2026-12-01T12:00:00Z",
                "input_tokens": 20,
                "output_tokens": 30,
            },
            provider="Cline",
            source_method="local_log",
        )
        self.assertEqual(row["total_tokens"], 50)

    def test_ai_timestamp_keeps_its_source_offset_while_storing_utc(self):
        row = normalize_ai_usage(
            {"timestamp": "2026-12-01T12:00:00+03:00", "total_tokens": 25},
            provider="Cline",
            source_method="local_log",
        )
        self.assertEqual(row["occurred_at_utc"], "2026-12-01T09:00:00+00:00")
        self.assertEqual(row["source_timezone"], "UTC+03:00")

    def test_date_only_ai_usage_is_marked_day_precision_in_istanbul(self):
        row = normalize_ai_usage(
            {"id": "daily-1", "date": "2026-12-01", "credits_used": 2.5},
            provider="Gemini",
            source_method="export",
        )
        self.assertEqual(row["timestamp_precision"], "day")
        self.assertEqual(row["occurred_at_utc"], "2026-11-30T21:00:00+00:00")
        self.assertEqual(row["source_timezone"], "Europe/Istanbul")
        self.assertEqual(row["credits_used"], "2.5")
        self.assertIsNone(row["total_tokens"])

    def test_screen_time_without_start_end_preserves_daily_precision(self):
        row = normalize_screen_time(
            {
                "date": "2026-12-01",
                "application": "Example Social",
                "category": "social_media",
                "duration_seconds": 1800,
                "operating_system": "Android",
            },
            source_method="export",
        )
        self.assertIsNone(row["start_utc"])
        self.assertIsNone(row["end_utc"])
        self.assertEqual(row["timestamp_precision"], "day")
        self.assertEqual(row["source_timezone"], "Europe/Istanbul")
        self.assertEqual(row["duration_seconds"], 1800)


if __name__ == "__main__":
    unittest.main()
