import unittest

from collector.scheduler import configured_sources, weather_status_for_coverage


class SchedulerConfigurationTests(unittest.TestCase):
    def test_weather_status_reflects_historical_and_forecast_coverage(self):
        self.assertEqual(weather_status_for_coverage(True, True), "complete")
        self.assertEqual(weather_status_for_coverage(False, True), "partial")
        self.assertEqual(weather_status_for_coverage(False, False), "pending")

    def test_missing_credentials_disable_network_sources(self):
        configured = configured_sources({})
        self.assertEqual(configured, {"github": False, "weather": False, "openrouter": False, "spotify": False})

    def test_each_source_requires_its_own_configuration(self):
        configured = configured_sources(
            {
                "GITHUB_USERNAME": "example-user",
                "GITHUB_TOKEN": "token",
                "WEATHER_LOCATION_LABEL": "Sample location",
                "WEATHER_LATITUDE": "10.0",
                "WEATHER_LONGITUDE": "20.0",
                "OPENROUTER_MANAGEMENT_KEY": "key",
                "SPOTIFY_CLIENT_ID": "client-id",
                "SPOTIFY_REFRESH_TOKEN": "refresh-token",
            }
        )
        self.assertEqual(configured, {"github": True, "weather": True, "openrouter": True, "spotify": True})

    def test_spotify_requires_both_client_and_refresh_token(self):
        self.assertFalse(configured_sources({"SPOTIFY_CLIENT_ID": "client-id"})["spotify"])


if __name__ == "__main__":
    unittest.main()
