import tempfile,unittest,threading,json
from pathlib import Path
from versioning import version_key,release_tag,select_release
from app_storage import migrate_config,read_config,atomic_json
from app_logging import LogStore,sanitize
class ApplicationUpgradeTests(unittest.TestCase):
    def test_version_migration(self):
        self.assertGreater(version_key("v1.13"),version_key("v1.12.14"))
        self.assertEqual(release_tag("1.13"),"v1.13")
        self.assertGreater(version_key("1.14"),version_key("1.13"))
        with self.assertRaises(ValueError):release_tag("1.13.0")
        releases=[{"tag_name":"v1.14","draft":True,"assets":[]},{"tag_name":"v1.13","draft":False,"assets":[{"name":"FishingAuto_V1.13.zip"},{"name":"SHA256SUMS.txt"}]}]
        self.assertEqual(select_release(releases,"1.12.14")["tag_name"],"v1.13")
    def test_config_backup_and_preservation(self):
        with tempfile.TemporaryDirectory() as t:
            h=Path(t);src=h/"FishingAutoLicensed"/"user"/"v1.12.14"/"FishingAuto"/"config.json"
            raw={"refill_rounds":22,"refill_hold_ms":30,"fps":120};atomic_json(src,raw)
            path=migrate_config(h/"new",h);self.assertEqual(read_config(path),raw)
            self.assertEqual(path.with_name("pre-v1.13-config.json").read_bytes(),src.read_bytes())
            atomic_json(path,{"refill_rounds":10});migrate_config(h/"new",h);self.assertEqual(read_config(path),{"refill_rounds":10})
    def test_invalid_migration_never_writes_destination(self):
        with tempfile.TemporaryDirectory() as t:
            h=Path(t);p=h/"new"/"config.json";atomic_json(p,{"fps":0})
            with self.assertRaises(ValueError):migrate_config(p.parent,h)
            self.assertFalse((h/"FishingAuto"/"config"/"config.json").exists())
    def test_log_bounds_threading_redaction_and_rotation(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"diagnostic.log";store=LogStore(path,limit=20)
            def write(n):
                for i in range(30):store.add(f"thread {n} item {i}","System")
            threads=[threading.Thread(target=write,args=(i,)) for i in range(4)]
            for x in threads:x.start()
            for x in threads:x.join()
            store.add("FA-"+"A"*48,"System")
            self.assertEqual(len(store.snapshot()[1]),20)
            self.assertNotIn("A"*48,path.read_text(encoding="utf-8"))
            self.assertIn("[REDACTED KEY]",path.read_text(encoding="utf-8"))
            self.assertNotIn("secretvalue",sanitize("password=secretvalue"))
            store.handler.maxBytes=100;store.add("unique message for rotation "*10,"System");self.assertTrue(path.with_name("diagnostic.log.1").exists())
            store.clear();self.assertFalse(store.snapshot()[1]);store.close()
    def test_central_log_ui(self):
        from main import App
        a=App()
        try:
            a.refill_panel.append("candidate refill diagnostic");a.log_viewer.refresh(True)
            self.assertIn("candidate refill diagnostic",a.log.get("1.0","end"))
            self.assertFalse(hasattr(a.refill_panel,"log"))
            a.log_viewer.search.set("does-not-exist");self.assertEqual(a.log_viewer.filtered,[])
        finally:a.root.destroy()
