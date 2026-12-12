import unittest

import collector.musicbrainz as musicbrainz
from collector.musicbrainz import lookup_artist_genres


class MusicBrainzGenreTests(unittest.TestCase):
    def setUp(self):
        musicbrainz._LAST_REQUEST_AT = None

    def test_uses_only_exact_artist_match_and_returns_genre_labels(self):
        requests = []
        delays = []

        def requester(url, *, headers):
            requests.append((url, headers))
            if "query=" in url:
                return {"artists": [{"id": "mbid-1", "name": "Example Artist", "genres": []}]}
            return {"id": "mbid-1", "genres": [{"name": "indie rock"}, {"name": "alternative rock"}]}

        result = lookup_artist_genres("Example Artist", requester=requester, sleep=delays.append)

        self.assertEqual(result["match_status"], "matched")
        self.assertEqual(result["musicbrainz_artist_id"], "mbid-1")
        self.assertEqual(result["genres"], ["alternative rock", "indie rock"])
        self.assertEqual(len(requests), 2)
        self.assertIn("User-Agent", requests[0][1])
        self.assertEqual(len(delays), 1)
        self.assertGreaterEqual(delays[0], 0.99)

    def test_ambiguous_artist_name_is_left_unmatched_without_genre_request(self):
        requests = []

        def requester(url, *, headers):
            requests.append(url)
            return {
                "artists": [
                    {"id": "mbid-1", "name": "Example Artist"},
                    {"id": "mbid-2", "name": "Example Artist"},
                ]
            }

        result = lookup_artist_genres("Example Artist", requester=requester, sleep=lambda _: None)

        self.assertEqual(result["match_status"], "ambiguous")
        self.assertEqual(result["genres"], [])
        self.assertEqual(len(requests), 1)

    def test_no_exact_match_is_reported_as_unmatched(self):
        result = lookup_artist_genres(
            "Example Artist",
            requester=lambda url, *, headers: {"artists": [{"id": "mbid", "name": "Example Artist Live"}]},
            sleep=lambda _: None,
        )

        self.assertEqual(result["match_status"], "unmatched")
        self.assertEqual(result["genres"], [])

    def test_truncated_search_results_are_not_claimed_as_unique(self):
        result = lookup_artist_genres(
            "Example Artist",
            requester=lambda url, *, headers: {"count": 40, "artists": [{"id": "mbid", "name": "Example Artist"}]},
            sleep=lambda _: None,
        )
        self.assertEqual(result["match_status"], "ambiguous")
        self.assertIsNone(result["musicbrainz_artist_id"])


if __name__ == "__main__":
    unittest.main()
