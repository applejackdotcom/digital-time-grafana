#!/bin/sh
set -eu

REPO_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$REPO_ROOT"
if command -v pmset >/dev/null 2>&1; then
  pmset -g log | docker compose --profile tools run --build --rm -T collector import-mac-power-log -
fi
docker compose --profile tools run --build --rm collector daily-refresh
