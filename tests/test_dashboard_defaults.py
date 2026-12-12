import json
import unittest
from pathlib import Path


class DashboardDefaultsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dashboard_path = Path(__file__).parents[1] / "grafana" / "dashboards" / "digital-time.json"
        cls.dashboard = json.loads(dashboard_path.read_text(encoding="utf-8"))

    def test_personal_data_is_selected_by_default(self):
        dataset = next(
            item for item in self.dashboard["templating"]["list"] if item["name"] == "dataset_kind"
        )
        self.assertEqual(dataset["current"]["value"], "personal")

    def test_heatmap_defaults_to_an_imported_personal_metric(self):
        heatmap = next(
            panel for panel in self.dashboard["panels"] if panel["type"] == "digital-time-panel"
        )
        self.assertEqual(heatmap["options"]["defaultMetric"], "mac_sleep_seconds")


if __name__ == "__main__":
    unittest.main()
