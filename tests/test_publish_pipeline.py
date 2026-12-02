import sys
from pathlib import Path
import tempfile
import unittest
import json
import hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from build_packages import build_app
from sync_native import sync
from import_fapp import import_package

class PublishPipelineTests(unittest.TestCase):
    def test_import_sync_immutable_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            app=root/"original"/"sample-app"
            app.mkdir(parents=True)
            meta={"id":"sample-app","name":"Sample App","version":"1.0.0","summary":"Test package"}
            (app/"manifest.json").write_text(json.dumps(meta))
            (app/"main.fsh").write_text("echo one\n")
            _,pkg=build_app(app)
            source=root/"sample.app.pkg"
            source.write_bytes(pkg)
            imported=import_package(source,root)
            sync(root)
            native=root/"site"/"native"
            old=native/"sample-app-v1.0.0.app.pkg"
            self.assertEqual(old.read_bytes(),pkg)
            self.assertIn(hashlib.sha256(pkg).hexdigest(),(native/"catalog.fcat").read_text())
            (imported/"main.fsh").write_text("echo modified\n")
            with self.assertRaises(ValueError):
                sync(root)
            meta["version"]="1.1.0"
            (app/"manifest.json").write_text(json.dumps(meta))
            (app/"main.fsh").write_text("echo two\n")
            _,pkg2=build_app(app)
            source.write_bytes(pkg2)
            import_package(source,root,replace=True)
            sync(root)
            self.assertEqual(old.read_bytes(),pkg)
            self.assertEqual((native/"sample-app-v1.1.0.app.pkg").read_bytes(),pkg2)
            self.assertIn("CAT|sample-app|1.1.0|",(native/"catalog.fcat").read_text())

    def test_reject_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"evil.app.pkg"
            src.write_bytes(b"FAPP/1\nid=../evil\nname=Evil Example\nversion=1.0.0\nsummary=Invalid path\n\necho test\n")
            with self.assertRaises(ValueError):
                import_package(src,root)
