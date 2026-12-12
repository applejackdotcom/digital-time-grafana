import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from collector.spotify_history import parse_extended_history_zip


class SpotifyHistoryImportTests(unittest.TestCase):
    def _archive(self, records):
        temporary = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
        temporary.close()
        archive_path = Path(temporary.name)
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("MyData/Streaming_History_Audio_2026-2027_0.json", json.dumps(records))
            archive.writestr("MyData/Streaming_History_Video_2026-2027_0.json", json.dumps([{"ignored": True}]))
        self.addCleanup(archive_path.unlink, missing_ok=True)
        return archive_path

    def test_parses_only_audio_allow_list_and_filters_before_istanbul_start_date(self):
        archive = self._archive(
            [
                {
                    "ts": "2026-08-31T20:59:59Z",
                    "ms_played": 180000,
                    "master_metadata_track_name": "Before range",
                    "master_metadata_album_artist_name": "Example Artist",
                    "spotify_track_uri": "spotify:track:before",
                },
                {
                    "ts": "2026-08-31T21:30:00Z",
                    "ms_played": 90000,
                    "master_metadata_track_name": "In range",
                    "master_metadata_album_artist_name": "Example Artist",
                    "spotify_track_uri": "spotify:track:in-range",
                    "ip_addr": "192.0.2.4",
                    "conn_country": "TR",
                    "user_agent": "private browser detail",
                    "incognito_mode": False,
                },
                {
                    "ts": "2026-09-01T00:00:00Z",
                    "ms_played": 30000,
                    "master_metadata_track_name": None,
                    "master_metadata_album_artist_name": None,
                    "spotify_track_uri": None,
                    "episode_name": "Podcast episode",
                },
            ]
        )

        rows = parse_extended_history_zip(archive, "2026-09-01")

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["played_at_utc"], "2026-08-31T21:30:00+00:00")
        self.assertIsNone(row["start_utc"])
        self.assertIsNone(row["end_utc"])
        self.assertEqual(row["listened_ms"], 90000)
        self.assertEqual(row["track_name"], "In range")
        self.assertEqual(row["artist_name"], "Example Artist")
        self.assertEqual(row["source_method"], "export")
        self.assertFalse({"ip_addr", "conn_country", "user_agent", "incognito_mode"} & row.keys())

    def test_reimporting_same_play_keeps_a_stable_record_id(self):
        archive = self._archive(
            [
                {
                    "ts": "2026-09-01T01:00:00Z",
                    "ms_played": 0,
                    "master_metadata_track_name": "Skipped track",
                    "master_metadata_album_artist_name": "Example Artist",
                    "spotify_track_uri": "spotify:track:skip",
                }
            ]
        )

        first = parse_extended_history_zip(archive, "2026-09-01")
        second = parse_extended_history_zip(archive, "2026-09-01")

        self.assertEqual(first[0]["source_record_id"], second[0]["source_record_id"])
        self.assertEqual(first[0]["listened_ms"], 0)
        self.assertIsNone(first[0]["start_utc"])
        self.assertIsNone(first[0]["end_utc"])

    def test_rejects_negative_listen_duration(self):
        archive = self._archive(
            [
                {
                    "ts": "2026-09-01T01:00:00Z",
                    "ms_played": -1,
                    "master_metadata_track_name": "Invalid track",
                    "master_metadata_album_artist_name": "Example Artist",
                    "spotify_track_uri": "spotify:track:invalid",
                }
            ]
        )

        with self.assertRaises(ValueError):
            parse_extended_history_zip(archive, "2026-09-01")


if __name__ == "__main__":
    unittest.main()
