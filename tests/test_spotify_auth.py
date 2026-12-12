import base64
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from urllib.parse import parse_qs, urlparse

from collector.spotify_auth import build_authorization_url, pkce_challenge, save_refresh_token, validate_redirect_uri


class SpotifyOAuthTests(unittest.TestCase):
    def test_authorization_url_uses_pkce_and_read_only_recent_history_scope(self):
        verifier = "a" * 64
        challenge = pkce_challenge(verifier)
        url = build_authorization_url("client-id", "http://127.0.0.1:8888/callback", "state-123", challenge)
        query = parse_qs(urlparse(url).query)

        self.assertEqual(query["scope"], ["user-read-recently-played"])
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertEqual(query["code_challenge"], [challenge])
        self.assertEqual(query["state"], ["state-123"])
        self.assertEqual(query["client_id"], ["client-id"])
        self.assertEqual(challenge, base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("="))

    def test_only_loopback_http_redirects_are_allowed(self):
        self.assertEqual(validate_redirect_uri("http://127.0.0.1:8888/callback"), ("127.0.0.1", 8888, "/callback"))
        with self.assertRaises(ValueError):
            validate_redirect_uri("http://localhost:8888/callback")
        with self.assertRaises(ValueError):
            validate_redirect_uri("https://example.com/callback")

    def test_refresh_token_update_preserves_existing_env_and_uses_private_file_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text("GITHUB_TOKEN=keep\nSPOTIFY_REFRESH_TOKEN=old\nOTHER=value\n", encoding="utf-8")

            save_refresh_token("new-refresh", env_file)

            lines = env_file.read_text(encoding="utf-8").splitlines()
            self.assertIn("GITHUB_TOKEN=keep", lines)
            self.assertIn("OTHER=value", lines)
            self.assertEqual(lines.count("SPOTIFY_REFRESH_TOKEN=new-refresh"), 1)
            self.assertFalse(any(line == "SPOTIFY_REFRESH_TOKEN=old" for line in lines))
            self.assertEqual(os.stat(env_file).st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
