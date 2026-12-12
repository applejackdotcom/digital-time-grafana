import unittest

from collector.weather import normalize_weather_response


class WeatherNormalizationTests(unittest.TestCase):
    def test_normalizes_hourly_utc_weather_and_keeps_unavailable_probability_null(self):
        rows = normalize_weather_response(
            {
                "hourly": {
                    "time": ["2025-01-01T00:00"],
                    "temperature_2m": [21.4],
                    "precipitation": [0.0],
                    "weather_code": [1],
                }
            },
            location_id="sample-location",
            location_label="Sample location",
            data_kind="historical_reanalysis",
            source_model="ERA5-Land",
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["occurred_at_utc"], "2025-01-01T00:00:00+00:00")
        self.assertEqual(rows[0]["temperature_c"], 21.4)
        self.assertEqual(rows[0]["precipitation_mm"], 0.0)
        self.assertIsNone(rows[0]["precipitation_probability"])
        self.assertEqual(rows[0]["data_kind"], "historical_reanalysis")
        self.assertEqual(rows[0]["source_model"], "ERA5-Land")

    def test_rejects_misaligned_hourly_arrays(self):
        with self.assertRaises(ValueError):
            normalize_weather_response(
                {"hourly": {"time": ["2025-01-01T00:00"], "temperature_2m": []}},
                location_id="sample-location",
                location_label="Sample location",
                data_kind="forecast",
                source_model="forecast",
            )


if __name__ == "__main__":
    unittest.main()
