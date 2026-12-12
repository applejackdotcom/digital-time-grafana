import unittest

from collector.time_range import local_date_bounds_utc


class TimeRangeTests(unittest.TestCase):
    def test_istanbul_day_bounds_convert_to_utc_for_summer_and_winter(self):
        summer_start, summer_end = local_date_bounds_utc("2026-07-01", "2026-07-01")
        winter_start, winter_end = local_date_bounds_utc("2026-12-01", "2026-12-01")
        self.assertEqual(summer_start.isoformat(), "2026-06-30T21:00:00+00:00")
        self.assertEqual(summer_end.isoformat(), "2026-07-01T21:00:00+00:00")
        self.assertEqual(winter_start.isoformat(), "2026-11-30T21:00:00+00:00")
        self.assertEqual(winter_end.isoformat(), "2026-12-01T21:00:00+00:00")

    def test_daylight_saving_transition_has_23_hour_day_in_dst_zone(self):
        start, end = local_date_bounds_utc(
            "2026-03-29", "2026-03-29", timezone_name="Europe/Berlin"
        )
        self.assertEqual((end - start).total_seconds(), 23 * 3600)


if __name__ == "__main__":
    unittest.main()
