import unittest,tempfile,os
from unittest.mock import patch,Mock
from pathlib import Path
import tkinter as tk
from main import App
import main
from pro_settings import KEYS,inspect_values,slider_number
from settings import DEFAULT

class FusionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=patch.dict(os.environ,{"LOCALAPPDATA":self.tmp.name});p.start();self.addCleanup(p.stop)
        p=patch.object(main,"ROOT",Path(self.tmp.name));p.start();self.addCleanup(p.stop)
        self.a=App();self.addCleanup(self.a.root.destroy)
        self.a.tabs.select(self.a.tuning_page);self.a.root.update()
        self.p=self.a.pro_settings
    def test_fields_and_defaults(self):
        self.assertEqual(set(self.p.entries),set(KEYS));self.assertEqual(len(KEYS),12)
        self.assertEqual(inspect_values({k:str(DEFAULT[k]) for k in KEYS},DEFAULT),({},set()))
    def test_precision_and_validation(self):
        a,p=self.a,self.p
        p.select("control_strength");p.on_slider("1.73");self.assertEqual(float(a.vars["control_strength"].get()),1.75)
        p.step_key("control_strength",-1);self.assertAlmostEqual(float(a.vars["control_strength"].get()),1.7)
        a.vars["fps"].set("139.5");self.assertIn("fps",p.invalid);self.assertTrue(a.start_button.instate(["disabled"]))
        with patch.object(main,"Engine") as ctor:a.toggle();ctor.assert_not_called()
        a.vars["fps"].set("139");self.assertNotIn("fps",p.invalid)
        self.assertTrue(p.save_button.instate(["!disabled"]))
        self.assertTrue(a.save());self.assertEqual(a.cfg["fps"],139);self.assertFalse(p.changed)
        a.vars["fps"].set("150");p.discard();self.assertEqual(a.vars["fps"].get(),"139")
        p.reset(("fps",));self.assertEqual(a.vars["fps"].get(),str(DEFAULT["fps"]))
        self.assertEqual(a.cfg["fps"],139)
    def test_distance_response_can_be_saved(self):
        self.p.select("distance_response")
        self.p.on_slider("1.73")
        self.assertEqual(float(self.a.vars["distance_response"].get()), 1.75)
        self.assertTrue(self.a.save())
        self.assertEqual(self.a.cfg["distance_response"], 1.75)

    def test_lock(self):
        a,p=self.a,self.p
        a.worker=Mock();a.worker.is_alive.return_value=True;a.engine=Mock();a.engine.stop.is_set.return_value=False
        a.update_engine_status(None)
        self.assertTrue(p.locked);self.assertTrue(all(e.instate(["disabled"]) for e in p.entries.values()))
        value=a.vars["control_strength"].get();p.reset(KEYS);p.step_key("control_strength",1);self.assertEqual(value,a.vars["control_strength"].get())
        self.assertFalse(a.save());self.assertEqual(a.start_button.cget("text"),"STOP / F10")
        a.worker.is_alive.return_value=False;a.update_engine_status(None);self.assertFalse(p.locked)
        self.assertTrue(all(e.instate(["!disabled"]) for e in p.entries.values()))
        a.worker=None;a.engine=None
    def test_layout(self):
        a,p=self.a,self.p
        for size in ("920x740","1060x760","1280x800","1920x1080"):
            a.root.geometry(size);a.root.update()
            self.assertTrue(p.footer.winfo_ismapped())
            self.assertGreater(p.canvas.winfo_height(),100)
            self.assertLess(p.left.winfo_rootx(),p.right.winfo_rootx())
            self.assertLessEqual(p.right.winfo_rootx()+p.right.winfo_width(),p.canvas.winfo_rootx()+p.canvas.winfo_width()+2)
            self.assertLessEqual(p.footer.winfo_rooty()+p.footer.winfo_height(),a.root.winfo_rooty()+a.root.winfo_height()+2)
            self.assertGreater(p.entries["mini_threshold"].winfo_width(),30)
            p.canvas.yview_moveto(1);a.root.update()
            self.assertLessEqual(p.entries["mini_threshold"].winfo_rooty()+p.entries["mini_threshold"].winfo_height(),p.canvas.winfo_rooty()+p.canvas.winfo_height()+3)
            p.canvas.yview_moveto(0)
class DpiLayoutTests(unittest.TestCase):
    def test_scaling_matrix(self):
        original=tk.Tk
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{"LOCALAPPDATA":tmp}):
            for percent in (100,125,150):
                def factory(*args,**kwargs):
                    root=original(*args,**kwargs);root.tk.call("tk","scaling",percent/100*96/72);return root
                with patch.object(tk,"Tk",side_effect=factory):
                    a=App()
                    try:
                        a.tabs.select(a.tuning_page);p=a.pro_settings
                        for size in ("920x740","1060x760","1280x800","1920x1080"):
                            a.root.geometry(size);a.root.update()
                            self.assertGreater(p.canvas.winfo_height(),80,(percent,size))
                            self.assertTrue(p.footer.winfo_ismapped(),(percent,size))
                            self.assertLessEqual(p.save_button.winfo_rootx()+p.save_button.winfo_width(),p.footer.winfo_rootx()+p.footer.winfo_width()+2,(percent,size))
                            self.assertLessEqual(p.right.winfo_rootx()+p.right.winfo_width(),p.canvas.winfo_rootx()+p.canvas.winfo_width()+2,(percent,size))
                            self.assertEqual(set(p.entries),set(KEYS))
                    finally:a.root.destroy()
