from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

from collector.ics import normalize_calendar_occurrences, parse_calendar


class IcsParsingTests(unittest.TestCase):
    def test_normalized_occurrence_maps_start_to_canonical_timestamp(self):
        rows = parse_calendar(
            """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:course-1
SUMMARY:MIS 233
DTSTART;TZID=Europe/Istanbul:20260907T100000
DTEND;TZID=Europe/Istanbul:20260907T110000
END:VEVENT
END:VCALENDAR
""",
            start_utc=datetime(2026, 9, 1, tzinfo=timezone.utc),
            end_utc=datetime(2026, 9, 30, tzinfo=timezone.utc),
        )
        normalized = normalize_calendar_occurrences(rows)
        self.assertEqual(normalized[0]["occurred_at_utc"], normalized[0]["start_utc"])
        self.assertEqual(normalized[0]["event_type"], "class")

    def test_expands_weekly_events_in_istanbul_and_excludes_exception(self):
        ics = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:course-1
SUMMARY:MIS 233
DTSTART;TZID=Europe/Istanbul:20260907T100000
DTEND;TZID=Europe/Istanbul:20260907T110000
RRULE:FREQ=WEEKLY;BYDAY=MO;UNTIL=20260921T235959Z
EXDATE;TZID=Europe/Istanbul:20260914T100000
END:VEVENT
END:VCALENDAR
"""
        rows = parse_calendar(
            ics,
            start_utc=datetime(2026, 9, 1, tzinfo=timezone.utc),
            end_utc=datetime(2026, 9, 30, tzinfo=timezone.utc),
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["course_label"], "MIS 233")
        self.assertEqual(rows[0]["start_utc"], "2026-09-07T07:00:00+00:00")
        self.assertEqual(rows[1]["start_utc"], "2026-09-21T07:00:00+00:00")
        self.assertTrue(all(row["source_record_id"].startswith("course-1:") for row in rows))

    def test_does_not_store_description_or_location(self):
        ics = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:private-class
SUMMARY:Course label
DESCRIPTION:Do not persist this
LOCATION:Private room
DTSTART;TZID=Europe/Istanbul:20260908T120000
DTEND;TZID=Europe/Istanbul:20260908T130000
END:VEVENT
END:VCALENDAR
"""
        rows = parse_calendar(
            ics,
            start_utc=datetime(2026, 9, 1, tzinfo=timezone.utc),
            end_utc=datetime(2026, 9, 30, tzinfo=timezone.utc),
        )
        self.assertEqual(len(rows), 1)
        self.assertNotIn("description", rows[0])
        self.assertNotIn("location", rows[0])

    def test_folded_lines_are_unfolded(self):
        ics = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:folded
SUMMARY:Course\n label
DTSTART;TZID=Europe/Istanbul:20260908T120000
DTEND;TZID=Europe/Istanbul:20260908T130000
END:VEVENT
END:VCALENDAR
"""
        rows = parse_calendar(
            ics,
            start_utc=datetime(2026, 9, 1, tzinfo=timezone.utc),
            end_utc=datetime(2026, 9, 30, tzinfo=timezone.utc),
        )
        self.assertEqual(rows[0]["course_label"], "Courselabel")


if __name__ == "__main__":
    unittest.main()
