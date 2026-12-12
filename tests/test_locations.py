import unittest
from datetime import datetime, timezone

from collector.locations import partition_location_periods


UTC = timezone.utc


class LocationPeriodTests(unittest.TestCase):
    def test_trip_period_overrides_sample_location_and_default_resumes_after(self):
        start = datetime(2026, 12, 1, tzinfo=UTC)
        end = datetime(2026, 12, 6, tzinfo=UTC)
        trip = {
            "location_id": "trip",
            "label": "Trip",
            "latitude": 40.7,
            "longitude": 29.9,
            "starts_at_utc": datetime(2026, 12, 3, tzinfo=UTC),
            "ends_at_utc": datetime(2026, 12, 5, tzinfo=UTC),
        }
        default = {"location_id": "sample-location", "label": "Sample location", "latitude": 10.0, "longitude": 20.0}

        segments = partition_location_periods(start, end, [trip], default_location=default)

        self.assertEqual(
            [(segment["location_id"], segment["start_utc"], segment["end_utc"]) for segment in segments],
            [
                ("sample-location", start, trip["starts_at_utc"]),
                ("trip", trip["starts_at_utc"], trip["ends_at_utc"]),
                ("sample-location", trip["ends_at_utc"], end),
            ],
        )

    def test_unknown_location_period_gaps_are_not_filled_without_default(self):
        start = datetime(2026, 12, 1, tzinfo=UTC)
        end = datetime(2026, 12, 6, tzinfo=UTC)
        trip = {
            "location_id": "trip",
            "label": "Trip",
            "latitude": 40.7,
            "longitude": 29.9,
            "starts_at_utc": datetime(2026, 12, 3, tzinfo=UTC),
            "ends_at_utc": datetime(2026, 12, 5, tzinfo=UTC),
        }
        segments = partition_location_periods(start, end, [trip])
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0]["start_utc"], trip["starts_at_utc"])
        self.assertEqual(segments[0]["end_utc"], trip["ends_at_utc"])


if __name__ == "__main__":
    unittest.main()
