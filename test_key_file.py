import ast, os, pathlib, re, sys, tempfile, unittest
from unittest.mock import patch
class KeyFileTests(unittest.TestCase):
    def test_both_clients(self):
        for name in ("admin_key_manager.py","license_client.py"):
            with self.subTest(client=name), tempfile.TemporaryDirectory() as tmp:
                src=pathlib.Path(__file__).with_name(name)
                tree=ast.parse(src.read_text(encoding="utf-8"))
                names={"key_path","read_key_file","save_entered_key","desktop_user_key_path"}
                funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
                ns={"os":os,"pathlib":pathlib,"sys":sys,"re":re,"__file__":str(src)}
                exec(compile(ast.Module(body=funcs,type_ignores=[]),str(src),"exec"),ns)
                admin = name == "admin_key_manager.py"
                f=pathlib.Path(tmp)/("adminkey.txt" if admin else "userkey.txt")
                variable = "FISHINGAUTO_ADMIN_KEY_FILE" if admin else "FISHINGAUTO_KEY_FILE"
                if name == "admin_key_manager.py":
                    with patch.dict(os.environ, clear=True), patch.object(sys, "frozen", True, create=True), patch.object(sys, "executable", str(f.with_name("FishingAuto_Admin.exe"))):
                        self.assertEqual(ns["key_path"](), f.resolve())
                with patch.dict(os.environ,{variable:str(f)}):
                    f.with_name("key.txt").write_text("old-admin-key")
                    self.assertEqual(ns["read_key_file"](),"")
                    f.write_text("  ")
                    self.assertEqual(ns["read_key_file"](),"")
                    ns["save_entered_key"]("test-only")
                    self.assertEqual(ns["read_key_file"](),"test-only")
                    ns["save_entered_key"]("other")
                    self.assertEqual(ns["read_key_file"](),"test-only")
                    f.write_text("first\nsecond")
                    with self.assertRaises(ValueError):ns["read_key_file"]()
                if not admin:
                    f.unlink()
                    old = f.with_name("key.txt")
                    with patch.dict(os.environ, {"FISHINGAUTO_KEY_FILE": str(old)}):
                        self.assertEqual(ns["desktop_user_key_path"](f.parent, f.parent), f)
                        self.assertFalse(f.exists())
                        old.write_text("FA-" + "A"*48)
                        self.assertEqual(ns["desktop_user_key_path"](f.parent, f.parent), f)
                        self.assertEqual(f.read_text().strip(), "FA-" + "A"*48)

if __name__=="__main__":unittest.main()
