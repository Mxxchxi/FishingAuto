import unittest
from unittest.mock import Mock
from independent_overlay import live_sample, render_game, OVERLAY_KEYS

class IndependentOverlayTests(unittest.TestCase):
    def setUp(self):
        self.a=Mock()
        self.a.overlay=None;self.a.overlay_failed=False
        self.a.engine.stop.is_set.return_value=False
        self.a.worker.is_alive.return_value=True
        self.a.engine.cfg={"deadband":12}
        self.a.vars={k:Mock() for k in OVERLAY_KEYS}
        for v in self.a.vars.values():v.get.return_value=True
        self.sample=(100,dict(left=0,top=0,width=1920,height=1080),dict(state="mini",fish=480,bar=(430,530)),"hold",10.0)
        self.a.engine.latest=self.sample
        self.factory=Mock()
        self.factory.return_value.draw.return_value=5
    def test_live_snapshot(self):
        self.assertEqual(live_sample(self.a.engine,self.a.worker,lambda:100,10.1),(self.sample,"live"))
        self.assertEqual(live_sample(self.a.engine,self.a.worker,lambda:101,10.1)[1],"game not focused")
        self.assertEqual(live_sample(self.a.engine,self.a.worker,lambda:100,11)[1],"stale frame")
    def test_direct_render(self):
        render_game(self.a,self.sample,"live",self.factory)
        self.factory.assert_called_once()
        self.a.overlay.draw.assert_called_once()
        self.assertTrue(self.a.engine.overlay_live)
        self.a.overlay_state.set.assert_called_with("Overlay: active / 5 canvas items")
    def test_guard_preserved(self):
        self.a.overlay_failed=True;self.a.game_overlay_error="Overlay appeared in capture"
        render_game(self.a,self.sample,"live",self.factory)
        self.factory.assert_not_called()
        self.assertFalse(self.a.engine.overlay_live)
        self.a.overlay_state.set.assert_called_with("Overlay: blocked: Overlay appeared in capture")
    def test_off_hides(self):
        self.a.overlay=Mock()
        self.a.vars["show_overlay"].get.return_value=False
        render_game(self.a,self.sample,"live",self.factory)
        self.a.overlay.hide.assert_called_once()
        self.assertFalse(self.a.engine.overlay_live)
    def test_empty_canvas(self):
        self.factory.return_value.draw.return_value=0
        render_game(self.a,self.sample,"live",self.factory)
        self.assertFalse(self.a.engine.overlay_live)
        self.a.overlay_state.set.assert_called_with("Overlay: no drawable components")
    def test_failure_reports_and_hides(self):
        self.factory.return_value.draw.side_effect=RuntimeError("native error")
        render_game(self.a,self.sample,"live",self.factory)
        self.a.overlay_error.assert_called_once_with("native error")
        self.assertFalse(self.a.engine.overlay_live)
