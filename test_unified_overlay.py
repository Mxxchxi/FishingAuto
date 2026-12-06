import unittest
from unittest.mock import Mock
from unified_overlay import UnifiedGameOverlay
from graph_overlay import OverlayWindow, GraphOverlay

class UnifiedOverlayTests(unittest.TestCase):
    def setUp(self):
        self.o=UnifiedGameOverlay.__new__(UnifiedGameOverlay)
        self.o.canvas=Mock();self.o.canvas.find_all.return_value=(1,2,3,4,5);self.o.show_at=Mock();self.o.hide=Mock()
        self.rect=dict(left=-100,top=40,width=1920,height=1080)
        self.r=dict(state="mini",fish=480,bar=(430,530))
        self.opts={k:True for k in ("show_overlay","overlay_tube","overlay_bar","overlay_deadband","overlay_fish","overlay_status")}
    def test_shared_window(self):
        self.assertTrue(issubclass(UnifiedGameOverlay,OverlayWindow))
        self.assertTrue(issubclass(GraphOverlay,OverlayWindow))
    def test_all_elements(self):
        self.o.draw(self.rect,self.r,12,"hold",self.opts)
        self.assertEqual(self.o.canvas.create_rectangle.call_count,3)
        self.o.canvas.create_oval.assert_called_once()
        self.o.canvas.create_text.assert_called_once()
        self.o.show_at.assert_called_once_with((-100,40,1920,1080))
    def test_switches_and_missing_detection(self):
        self.opts["overlay_tube"]=False
        self.opts["overlay_status"]=False
        self.o.draw(self.rect,dict(state="mini",fish=None,bar=None),12,"release",self.opts)
        self.o.canvas.create_rectangle.assert_not_called()
        self.o.canvas.create_oval.assert_not_called()
        self.o.canvas.create_text.assert_not_called()
    def test_off(self):
        self.opts["show_overlay"]=False
        self.o.draw(self.rect,self.r,12,"hold",self.opts)
        self.o.hide.assert_called_once()
        self.o.show_at.assert_not_called()
