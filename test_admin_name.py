import ast, pathlib, unittest
from unittest.mock import Mock
class AdminNameTests(unittest.TestCase):
    def setUp(self):
        self.src=pathlib.Path(__file__).with_name("admin_key_manager.py").read_text(encoding="utf-8")
        self.tree=ast.parse(self.src)
        self.api=Mock();self.refresh=Mock();self.dialog=Mock();self.msg=Mock()
        self.ns={"selected_id":lambda:"test-id","cached_rows":[{"id":"test-id","note":"Old"}],"api":self.api,"refresh":self.refresh,"simpledialog":self.dialog,"messagebox":self.msg,"root":None}
        f=next(n for n in self.tree.body if isinstance(n,ast.FunctionDef) and n.name=="edit_name")
        exec(compile(ast.Module(body=[f],type_ignores=[]),"<admin-test>","exec"),self.ns)
    def test_rename(self):
        self.dialog.askstring.return_value="  ชื่อใหม่  "
        self.ns["edit_name"]()
        self.api.assert_called_once_with("rename",id="test-id",name="ชื่อใหม่",expected_name="Old")
        self.refresh.assert_called_once()
    def test_cancel_and_invalid(self):
        for v in (None,"","  ","a"*201,"a\nb","Old"):
            self.dialog.askstring.return_value=v;self.ns["edit_name"]()
        self.api.assert_not_called()
    def test_stale_refresh(self):
        self.dialog.askstring.return_value="New";self.api.side_effect=RuntimeError("STALE_NAME")
        self.ns["edit_name"]();self.msg.showerror.assert_called_once();self.refresh.assert_called_once()
    def test_ui_contract(self):
        self.assertIn('text="Name"',self.src);self.assertIn('Search Name / ID',self.src)
        self.assertIn('tree.bind("<F2>",edit_name)',self.src)
        self.assertNotIn('Set Expiry',self.src);self.assertNotIn('if mode=="expiry"',self.src)
        self.assertIn('("Edit Name (F2)",edit_name)',self.src)
        self.assertIn('x["operation"]=="rename"',self.src)
