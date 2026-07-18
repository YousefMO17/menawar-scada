from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest


class ScadaSmokeTest(unittest.TestCase):
    def test_dashboard_renders_without_cloud_credentials(self):
        app_path = Path(__file__).resolve().parents[1] / "solar_scada.py"
        app = AppTest.from_file(str(app_path), default_timeout=30)
        app.run()
        self.assertEqual(list(app.exception), [])


if __name__ == "__main__":
    unittest.main()
