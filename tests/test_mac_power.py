import unittest

from collector.mac_power import parse_pmset_power_log


class MacPowerLogTests(unittest.TestCase):
    def test_uses_explicit_sleep_state_duration_and_ignores_dark_wake(self):
        log = """
2026-12-07 23:30:00 +0300 Sleep                 Entering Sleep state due to 'Clamshell Sleep' 1234 secs
2026-12-08 02:00:00 +0300 DarkWake              DarkWake from Deep Idle [CDNVA] : due to rtc/Maintenance
2026-12-08 06:15:00 +0300 Wake                  Wake from Standby [CDNVA] : due to EC.LidOpen
"""

        result = parse_pmset_power_log(log)

        self.assertEqual(len(result["records"]), 1)
        event = result["records"][0]
        self.assertEqual(event["event_type"], "system_sleep")
        self.assertEqual(event["start_utc"], "2026-12-07T20:30:00+00:00")
        self.assertEqual(event["end_utc"], "2026-12-07T20:50:34+00:00")
        self.assertEqual(event["duration_seconds"], 1234)
        self.assertEqual(event["source_method"], "local_log_explicit_duration")
        self.assertEqual(event["source_timezone"], "+0300")

    def test_unmatched_sleep_is_not_invented_as_a_completed_interval(self):
        log = "2026-12-08 23:30:00 +0300 Sleep Entering Sleep state\n"

        result = parse_pmset_power_log(log)

        self.assertEqual(result["records"], [])
        self.assertEqual(result["coverage_start_utc"], "2026-12-08T20:30:00+00:00")
        self.assertEqual(result["coverage_end_utc"], "2026-12-08T20:30:00+00:00")
        self.assertFalse(result["complete_coverage"])

    def test_sleep_row_that_only_enters_darkwake_is_not_a_sleep_interval(self):
        log = """
2026-12-08 10:00:00 +0300 Sleep Entering DarkWake state due to 'Clamshell Sleep' 3600 secs
2026-12-08 11:00:00 +0300 Wake Wake from Standby
"""
        result = parse_pmset_power_log(log)
        self.assertEqual(result["records"], [])

    def test_duplicate_or_darkwake_rows_do_not_create_extra_sleep_intervals(self):
        log = """
2026-12-08 10:00:00 +0300 Wake Wake from Standby
2026-12-08 10:30:00 +0300 Sleep Entering Sleep state 900 secs
2026-12-08 10:30:00 +0300 Sleep Entering Sleep state 900 secs
2026-12-08 10:30:15 +0300 Wake Wake from Standby
2026-12-08 11:00:00 +0300 Sleep Entering DarkWake state 900 secs
2026-12-08 11:15:00 +0300 Wake Wake from Standby
"""

        result = parse_pmset_power_log(log)

        self.assertEqual(len(result["records"]), 1)
        self.assertEqual(result["records"][0]["duration_seconds"], 900)


if __name__ == "__main__":
    unittest.main()
