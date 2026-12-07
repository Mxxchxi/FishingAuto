import unittest, tempfile, os, queue
from unittest.mock import patch,Mock
from adaptive_display import Display
from responsive_ui import reveal
from main import App,Engine
from settings import DEFAULT
import main

class RefillCenterTests(unittest.TestCase):
    def test_tab_layout(self):
        for scale in (100,125,150,175,200):
            d=Display(0,0,1360,768-round(40*scale/100),round(96*scale/100))
            with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{"LOCALAPPDATA":tmp}),patch("adaptive_display.monitor_info",return_value=d):
                a=App()
                try:
                    a.tabs.select(a.refill_page);a.root.update();p=a.refill_panel
                    self.assertEqual([a.tabs.tab(x,"text") for x in a.tabs.tabs()],["Dashboard","Settings","Refill","Overlay","Theme","Logs"])
                    for w in [p.switch,*p.controls.values(),p.test_button,p.test_l_button,p.preview_button,p.stop_button,p.save_button,p.reset_button]:
                        reveal(p.surface.canvas,w)
                        c=p.surface.canvas
                        self.assertTrue(w.winfo_ismapped(),(scale,str(w)))
                        self.assertGreater(w.winfo_width(),1)
                        self.assertGreaterEqual(w.winfo_rooty(),c.winfo_rooty()-3,(scale,str(w)))
                        self.assertLessEqual(w.winfo_rooty()+w.winfo_height(),c.winfo_rooty()+c.winfo_height()+3,(scale,str(w)))
                        self.assertGreaterEqual(w.winfo_rootx(),c.winfo_rootx()-3,(scale,str(w)))
                        self.assertLessEqual(w.winfo_rootx()+w.winfo_width(),c.winfo_rootx()+c.winfo_width()+3,(scale,str(w)))
                finally:a.root.tk.call("tk","scaling",96/72);a.root.destroy()
    def test_worker_exclusion_and_license(self):
        a=App()
        try:
            a.vars["auto_refill_bait"].set(False)
            with patch.object(main,"Engine") as engine,patch.object(main.threading,"Thread") as thread:
                thread.return_value.is_alive.return_value=True
                a.start_refill_test()
                engine.assert_called_once();thread.assert_called_once()
                self.assertIs(thread.call_args.kwargs["target"],engine.return_value.run_refill_test)
                self.assertTrue(a.refill_panel.test_button.instate(["disabled"]))
                a.start_refill_test();engine.assert_called_once()
                a.toggle();engine.return_value.stop.set.assert_called_once()
                thread.return_value.is_alive.return_value=False;a.license_allowed=False
                a.start_refill_test();engine.assert_called_once()
        finally:a.root.destroy()
    def test_stats_and_steps(self):
        a=App()
        try:
            p=a.refill_panel
            p.event(dict(kind="begin",test=True));p.event(dict(kind="focus",message="Activating game"))
            self.assertEqual(p.status.get(),"FOCUSING GAME")
            p.event(dict(kind="diagnostic",message="bait=0.82/0.87 MISS"));self.assertTrue(any("bait=0.82" in r[3] for r in a.log_store.snapshot()[1]))
            p.event(dict(kind="phase",message="MAX verified"));self.assertEqual(p.sequence[4].get(),"ACTIVE")
            p.event(dict(kind="end",test=True,result="PASS",message="UI complete"));self.assertEqual(p.total,1);self.assertEqual(p.tests,1)
            p.event(dict(kind="begin",test=False));p.event(dict(kind="end",test=False,result="FAIL",message="timeout"));self.assertEqual(p.total,1)
            p.event(dict(kind="schedule",next="9 Rounds"));self.assertEqual(p.next_text.get(),"9 Rounds")
        finally:a.root.destroy()
    def test_cancel_and_focus_failure(self):
        for cancel in (True,False):
            q=queue.Queue();e=Engine(DEFAULT.copy(),q);e.keys=Mock()
            e.stop=Mock();e.stop.wait.return_value=cancel;e.stop.is_set.return_value=cancel
            with patch.object(main,"find_refill_window",return_value=1) as find,patch.object(main,"focus_refill_window",side_effect=main.RefillError("REFILL_TEST_FOCUS_DENIED")) as focus,patch.object(e,"refill_bait") as run:
                e.run_refill_test();run.assert_not_called();e.keys.key.assert_not_called();e.keys.release.assert_called_once()
                if cancel:find.assert_not_called();focus.assert_not_called()
                else:focus.assert_called_once_with(1,e.stop)
            events=[v for k,v in list(q.queue) if k=="refill_event"]
            self.assertEqual(events[-1]["result"],"CANCELLED" if cancel else "FAIL")
            self.assertFalse(any(x["kind"]=="countdown" for x in events))
    def test_live_test_adapter_idle_gate(self):
        import numpy as np
        rect=dict(left=0,top=0,width=1920,height=1080)
        for state in ("mini","idle"):
            e=Engine(DEFAULT.copy(),queue.Queue());e.keys=Mock();e.stop=Mock();e.stop.wait.return_value=False;e.stop.is_set.return_value=False
            with patch.object(main,"find_refill_window",return_value=1),patch.object(main,"focus_refill_window") as focus,patch.object(main.U,"GetForegroundWindow",return_value=1),patch.object(main.U,"IsWindow",return_value=True),patch.object(main.U,"IsIconic",return_value=False),patch.object(main,"window_title",return_value="FiveM"),patch.object(main,"region",return_value=rect),patch("desktop_capture.DesktopCapture") as cap,patch.object(main,"Detector") as detector,patch.object(main,"RefillVision") as vision,patch.object(e,"refill_bait") as refill:
                cap.return_value.__enter__.return_value.grab.return_value=np.zeros((1080,1920,4),np.uint8)
                detector.return_value.detect.return_value={"state":state};vision.return_value.scan.return_value={}
                e.run_refill_test();focus.assert_called_once_with(1,e.stop)
                if state=="idle":refill.assert_called_once_with(cap.return_value.__enter__.return_value,1,rect,vision.return_value,test=True)
                else:refill.assert_not_called()
                e.keys.release.assert_called_once()
