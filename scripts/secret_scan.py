#!/usr/bin/env python3
"""Find common committed credential formats without echoing credential text."""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".skills-review", "node_modules", "__pycache__", ".pytest_cache", "dist", "coverage"}
SKIP_SUFFIXES = {".ics", ".csv", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".zip"}
PATTERNS = (
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("OpenRouter key", re.compile(r"\bsk-or-v1-[a-fA-F0-9]{32,}\b")),
    ("OpenAI key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
)


def scan() -> list[tuple[str, int, str]]:
    findings: list[tuple[str, int, str]] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        is_local_env = path.name == ".env" or (
            path.name.startswith(".env.") and path.name != ".env.example"
        )
        if is_local_env:
            indexed = subprocess.run(
                ["git", "ls-files", "--error-unmatch", "--", str(path.relative_to(ROOT))],
                cwd=ROOT,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if indexed.returncode != 0:
                continue
        if path.suffix.lower() in SKIP_SUFFIXES or path.stat().st_size > 2_000_000:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeError, OSError):
            continue
        for line_number, line in enumerate(text.splitlines(), 1):
            for label, pattern in PATTERNS:
                if pattern.search(line):
                    findings.append((str(path.relative_to(ROOT)), line_number, label))
    return findings


def main() -> int:
    findings = scan()
    if findings:
        for path, line_number, label in findings:
            print(f"Potential {label}: {path}:{line_number}")
        print(f"Secret scan found {len(findings)} potential credential(s).", file=sys.stderr)
        return 1
    print("Secret scan passed; no common credential formats found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
