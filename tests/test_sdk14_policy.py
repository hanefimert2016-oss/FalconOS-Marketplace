import json
import tempfile
import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from build_packages import build_app

class SDK14PolicyTest(unittest.TestCase):
    def test_extended_and_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            app=Path(d)/"sdk14-test"
            app.mkdir()
            (app/"manifest.json").write_text(json.dumps({"id":"sdk14-test","name":"SDK Test","version":"1.0.0","summary":"Native SDK policy test"}))
            source=app/"main.fsh"
            source.write_text("#ui:input=Name|name\n#ui:canvas=Drawing\n#ui:rect=0|0|500|500|#123456\n"+"# padding\n"*450+"echo ready\n")
            _,raw=build_app(app)
            self.assertGreater(len(raw),4096)
            self.assertLessEqual(len(raw),8191)
            source.write_text("#ui:rect=0|0|2000|20|#123456\necho ready\n")
            with self.assertRaises(ValueError): build_app(app)
            source.write_text("#ui:button=Unsafe|echo ready; reboot\necho ready\n")
            with self.assertRaises(ValueError): build_app(app)
