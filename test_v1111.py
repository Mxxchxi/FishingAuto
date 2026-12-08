import unittest
from controls import control_hold
from settings import DEFAULT, validate,DEFAULT
from overlay_preview import fit_16_9
from PIL import Image
from main import App
from unittest.mock import patch
import tempfile, os

class StrengthTests(unittest.TestCase):
    def test_default_equivalence(self):
        for err in (-20,-5,0,5,20):
            for vel in (-40,0,40):
                for held in (False,True):
                    predicted=err+.5*vel
                    self.assertEqual(control_hold(err,vel,.5,5,1,held),predicted>5 or (held and predicted>-5))
    def test_gain(self):
        self.assertFalse(control_hold(4,0,.5,5,1,False))
        self.assertTrue(control_hold(4,0,.5,5,2,False))
        self.assertFalse(control_hold(8,0,.5,5,.5,False))
        self.assertFalse(control_hold(-4,0,.5,5,2,True))
    def test_config(self):
        self.assertEqual(validate({})["control_strength"],DEFAULT["control_strength"])
        for n in (.1,3.):self.assertEqual(validate({"control_strength":n})["control_strength"],n)
        for n in (0,4,float("nan")):
            with self.assertRaises(ValueError):validate({"control_strength":n})

class OverlayPageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=patch.dict(os.environ,{"LOCALAPPDATA":self.tmp.name});p.start();self.addCleanup(p.stop)
        self.a=App();self.addCleanup(self.a.root.destroy)
        self.a.tabs.select(self.a.dashboard_page);self.a.root.update()
    def test_fit(self):
        self.assertEqual(fit_16_9(640,360),(0,0,640,360))
        self.assertEqual(fit_16_9(1000,360),(180,0,640,360))
        self.assertEqual(fit_16_9(640,600),(0,120,640,360))
    def test_layout(self):
        a=self.a
        for size in ("920x740","1060x760","1200x900"):
            a.root.geometry(size);a.root.update()
            a.tabs.select(a.overlay_page);a.root.update()
            self.assertLess(a.game_overlay_card.winfo_rootx(),a.telemetry_card.winfo_rootx())
            a.tabs.select(a.dashboard_page);a.root.update()
            self.assertGreater(a.preview.winfo_height(),60)
            x,y,w,h=a.preview.viewport
            self.assertGreaterEqual(x,0);self.assertGreaterEqual(y,0)
            self.assertLessEqual(x+w,a.preview.winfo_width())
            self.assertLessEqual(y+h,a.preview.winfo_height())
            self.assertAlmostEqual(w/h,16/9,delta=.03)
    def test_simulation_controls(self):
        a=self.a
        a.vars["show_overlay"].set(True);a.vars["overlay_tube"].set(True)
        self.assertTrue(a.preview.find_withtag("tube"))
        a.vars["show_overlay"].set(False)
        self.assertFalse(a.preview.find_withtag("tube"))
        self.assertTrue(all(c.instate(["disabled"]) for c in a.overlay_checks))
        a.display_graph.set(True);a.display_statistics.set(True)
        a.corner_buttons["Bottom Left"].invoke()
        self.assertEqual(a.overlay_position.get(),"Bottom Left")
        x,y,w,h=a.preview.viewport; box=a.preview.coords("telemetry")
        self.assertLess(box[0],x+w/2);self.assertGreater(box[1],y+h/2)
        a.overlay_opacity.set(50);self.assertEqual(a.opacity_text.get(),"50%")
        a.display_graph.set(False);a.display_statistics.set(False)
        self.assertFalse(a.preview.find_withtag("telemetry"))
    def test_live_image(self):
        a=self.a;a.preview.set_frame(Image.new("RGB",(640,360),"blue"))
        self.assertTrue(a.preview.find_withtag("live"));self.assertEqual(a.preview_mode.get(),"LIVE DEBUG FRAME")
        a.preview.set_frame(None)
        self.assertFalse(a.preview.find_withtag("live"));self.assertTrue(a.preview.find_withtag("viewport"))
