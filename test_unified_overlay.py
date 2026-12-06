import unittest
from unittest.mock import Mock,patch
from unified_overlay import UnifiedGameOverlay

class UnifiedOverlayTests(unittest.TestCase):
    def setUp(self):
        self.o=UnifiedGameOverlay(Mock(),None)
        self.rect=dict(left=-100,top=40,width=1920,height=1080)
        self.r=dict(state="mini",fish=480,bar=(430,530))
        self.opts={k:True for k in ("show_overlay","overlay_tube","overlay_bar","overlay_deadband","overlay_fish","overlay_status")}
    def test_all_elements(self):
        with patch("unified_overlay.OverlayWindow",side_effect=lambda *a,**k:Mock()) as factory:
            self.assertEqual(self.o.draw(self.rect,self.r,12,"hold",self.opts),12)
            self.assertEqual(factory.call_count,12)
            for call in factory.call_args_list:self.assertEqual(call.kwargs,dict(transparent=False))
            for w in self.o.windows.values():
                pos=w.show_at.call_args.args[0]
                self.assertLess(pos[2],1920);self.assertLess(pos[3],1080)
            self.o.destroy();self.assertFalse(self.o.windows)
    def test_switches(self):
        with patch("unified_overlay.OverlayWindow",side_effect=lambda *a,**k:Mock()):
            self.o.draw(self.rect,self.r,12,"hold",self.opts)
            self.opts["overlay_fish"]=False
            self.assertEqual(self.o.draw(self.rect,self.r,12,"hold",self.opts),11)
            self.o.windows["fish"].hide.assert_called()
    def test_off(self):
        self.opts["show_overlay"]=False
        self.assertEqual(self.o.draw(self.rect,self.r,12,"hold",self.opts),0)
