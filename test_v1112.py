import unittest, tempfile, os
from unittest.mock import patch,Mock
from main import App
from modern_ui import engine_state

class EngineStatusTests(unittest.TestCase):
    def test_states(self):
        for args,expected in [((False,False,False,False,"READY"),"STOPPED"),((True,False,False,False,"STARTING"),"STARTING"),((False,True,False,True,"MINI"),"RUNNING"),((False,True,False,False,"Game not focused"),"WAITING"),((False,True,True,False,"MINI"),"WAITING"),((False,False,False,False,"ERROR: failed"),"ERROR")]:
            self.assertEqual(engine_state(*args)[0],expected)
class RedesignTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=patch.dict(os.environ,{"LOCALAPPDATA":self.tmp.name});p.start();self.addCleanup(p.stop)
        self.a=App();self.addCleanup(self.a.root.destroy);self.a.root.update()
    def test_dashboard(self):
        a=self.a
        self.assertIs(a.preview.master,a.preview_card)
        self.assertIs(a.preview_card.master.master,a.dashboard_content)
        self.assertIs(a.dash_scroll.master,a.dashboard_page)
        self.assertFalse(hasattr(a,"tube"));self.assertFalse(hasattr(a,"chart"))
        self.assertFalse(hasattr(a,"graph_card"))
        self.assertGreater(a.preview.winfo_width(),a.quick_card.winfo_width())
        self.assertEqual(a.engine_state.get(),"STOPPED")
        self.assertEqual(a.start_button.cget("text"),"START / F10")
    def test_switches(self):
        a=self.a
        self.assertEqual(a.quick_switches["show_overlay"].cget("style"),"Toggle.TCheckbutton")
        a.vars["show_overlay"].set(True)
        a.quick_switches["show_overlay"].invoke()
        self.assertFalse(a.vars["show_overlay"].get())
        self.assertTrue(all(c.instate(["disabled"]) for c in a.overlay_checks))
        a.game_switch.invoke()
        self.assertTrue(a.vars["show_overlay"].get())
        self.assertTrue(a.quick_switches["show_overlay"].instate(["selected"]))
        self.assertTrue(all(not c.instate(["disabled"]) for c in a.overlay_checks))
    def test_status_button(self):
        a=self.a
        a.worker=Mock();a.worker.is_alive.return_value=True
        a.engine=Mock();a.engine.stop.is_set.return_value=False
        a.update_engine_status(object())
        self.assertEqual(a.engine_state.get(),"RUNNING")
        self.assertEqual(a.start_button.cget("text"),"STOP / F10")
        self.assertEqual(a.start_button.cget("style"),"Stop.TButton")
        a.update_engine_status(None);self.assertEqual(a.engine_state.get(),"WAITING")
        a.worker.is_alive.return_value=False
        a.status.set("ERROR: example");a.update_engine_status(None)
        self.assertEqual(a.engine_state.get(),"ERROR")
        a.status.set("STOPPED");a.update_engine_status(None)
        self.assertEqual(a.engine_state.get(),"STOPPED")
        a.engine=None;a.worker=None
