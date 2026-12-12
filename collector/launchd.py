"""macOS LaunchAgent configuration for daily local data refreshes."""

from pathlib import Path


LABEL = "com.example.digital-time-refresh"


def daily_refresh_launch_agent(repo_root: Path, home: Path) -> dict[str, object]:
    repo_root = Path(repo_root).resolve()
    home = Path(home).resolve()
    logs = home / "Library" / "Logs"
    return {
        "Label": LABEL,
        "ProgramArguments": ["/bin/sh", str(repo_root / "scripts" / "daily-refresh.sh")],
        "WorkingDirectory": str(repo_root),
        "StartCalendarInterval": {"Hour": 7, "Minute": 0},
        "RunAtLoad": False,
        "StandardOutPath": str(logs / "digital-time-refresh.log"),
        "StandardErrorPath": str(logs / "digital-time-refresh.err.log"),
        "EnvironmentVariables": {
            "HOME": str(home),
            "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        },
    }
