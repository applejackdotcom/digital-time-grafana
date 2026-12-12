import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import secret_scan


class SecretScanTests(unittest.TestCase):
    def test_skips_local_env_but_scans_env_example(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env").write_text("marker\n", encoding="utf-8")
            (root / ".env.local").write_text("marker\n", encoding="utf-8")
            (root / ".env.example").write_text("marker\n", encoding="utf-8")
            patterns = (("test marker", re.compile(r"marker")),)

            with patch.object(secret_scan, "ROOT", root), patch.object(
                secret_scan, "PATTERNS", patterns
            ):
                findings = secret_scan.scan()

        self.assertEqual(findings, [(".env.example", 1, "test marker")])

    def test_scans_env_if_it_is_explicitly_added_to_git(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / ".gitignore").write_text(".env\n", encoding="utf-8")
            (root / ".env").write_text("marker\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "-f", ".env"], check=True)
            patterns = (("test marker", re.compile(r"marker")),)

            with patch.object(secret_scan, "ROOT", root), patch.object(
                secret_scan, "PATTERNS", patterns
            ):
                findings = secret_scan.scan()

        self.assertEqual(findings, [(".env", 1, "test marker")])


if __name__ == "__main__":
    unittest.main()
