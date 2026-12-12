import unittest
from pathlib import Path

from collector.launchd import daily_refresh_launch_agent


class LaunchdScheduleTests(unittest.TestCase):
    def test_daily_refresh_runs_at_seven_in_the_repository_directory(self):
        root = Path("/Users/example/project")
        home = Path("/Users/example")

        result = daily_refresh_launch_agent(root, home)

        self.assertEqual(result["Label"], "com.example.digital-time-refresh")
        self.assertEqual(result["ProgramArguments"], ["/bin/sh", str(root / "scripts/daily-refresh.sh")])
        self.assertEqual(result["WorkingDirectory"], str(root))
        self.assertEqual(result["StartCalendarInterval"], {"Hour": 7, "Minute": 0})
        self.assertFalse(result["RunAtLoad"])
        self.assertEqual(result["StandardOutPath"], str(home / "Library/Logs/digital-time-refresh.log"))


if __name__ == "__main__":
    unittest.main()
