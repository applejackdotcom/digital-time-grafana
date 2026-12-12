#!/bin/sh
set -eu

ACTION=${1:-install}
REPO_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
LABEL=com.example.digital-time-refresh
PLIST_PATH="$HOME/Library/LaunchAgents/$LABEL.plist"
DOMAIN="gui/$(id -u)"

case "$ACTION" in
  install)
    mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
    cd "$REPO_ROOT"
    python3 - "$REPO_ROOT" "$HOME" "$PLIST_PATH" <<'PY'
import plistlib
import sys
from pathlib import Path

from collector.launchd import daily_refresh_launch_agent

repo_root, home, destination = map(Path, sys.argv[1:])
with destination.open("wb") as stream:
    plistlib.dump(daily_refresh_launch_agent(repo_root, home), stream, sort_keys=True)
destination.chmod(0o600)
PY
    if launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
      launchctl bootout "$DOMAIN/$LABEL"
    fi
    launchctl bootstrap "$DOMAIN" "$PLIST_PATH"
    printf 'Daily refresh installed for 07:00 local time.\n'
    ;;
  uninstall)
    if launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
      launchctl bootout "$DOMAIN/$LABEL"
    fi
    rm -f "$PLIST_PATH"
    printf 'Daily refresh removed.\n'
    ;;
  *)
    printf 'Usage: %s [install|uninstall]\n' "$0" >&2
    exit 2
    ;;
esac
