import unittest,tempfile,json,queue
from pathlib import Path
from unittest.mock import Mock,patch
import numpy as np
import cv2
import main
from bait_refill import RefillVision,REFILL_TIMEOUT,THRESHOLDS,ROIS,save_refill_debug,score_summary,RefillError,RefillCancelled,run_refill
from settings import DEFAULT
class RefillFocusTests(unittest.TestCase):
    def test_activation_and_denial(self):
        stop=Mock();stop.is_set.return_value=False;stop.wait.return_value=False
        for accepted in (True,False):
            with patch.object(main.U,"IsWindow",return_value=True),patch.object(main.U,"IsIconic",return_value=False),patch.object(main.U,"SetForegroundWindow") as focus,patch.object(main.U,"GetForegroundWindow",side_effect=[2,1] if accepted else [2]*21):
                if accepted:main.focus_refill_window(1,stop)
                else:
                    with self.assertRaisesRegex(RefillError,"FOCUS_DENIED"):main.focus_refill_window(1,stop)
                focus.assert_called_once_with(1)
    def test_restore_minimized_and_cancel(self):
        stop=Mock();stop.is_set.return_value=False;stop.wait.return_value=False
        with patch.object(main.U,"IsWindow",return_value=True),patch.object(main.U,"IsIconic",side_effect=[True,False]),patch.object(main.U,"ShowWindowAsync") as show,patch.object(main.U,"SetForegroundWindow") as focus,patch.object(main.U,"GetForegroundWindow",side_effect=[2,1]):
            main.focus_refill_window(1,stop);show.assert_called_once_with(1,9);focus.assert_called_once_with(1)
        stop.is_set.return_value=True
        with patch.object(main.U,"SetForegroundWindow") as focus:
            with self.assertRaises(RefillCancelled):main.focus_refill_window(1,stop)
            focus.assert_not_called()
    def test_scores_at_both_resolutions(self):
        v=RefillVision()
        for w,h in ((1360,768),(1920,1080)):
            frame=np.zeros((h,w,3),np.uint8);hits=v.scan(frame)
            self.assertEqual(set(v.last_scores),set(ROIS));self.assertFalse(hits)
            for name,d in v.last_scores.items():
                self.assertEqual(d["threshold"],THRESHOLDS[name]);self.assertFalse(d["matched"])
                self.assertEqual(d["roi"],list(ROIS[name]));self.assertIn("point",d)
            self.assertIn("bait=",score_summary(v.last_scores))
    def test_local_debug_overwrite_unicode(self):
        v=RefillVision();frame=np.zeros((768,1360,3),np.uint8);v.scan(frame)
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/"ทดสอบ";rect=dict(left=-1360,top=0,width=1360,height=768)
            for reason in ("first","REFILL_TIMEOUT: right-side worm bait"):
                image,meta=save_refill_debug(frame,v.last_scores,rect,reason,directory)
            self.assertEqual(len(list(directory.iterdir())),2)
            d=json.loads(meta.read_text(encoding="utf-8"));self.assertEqual(d["reason"],reason);self.assertEqual(d["frame_size"],[1360,768]);self.assertEqual(d["client_rect"],rect)
            self.assertEqual(set(d["scores"]),set(ROIS));np.testing.assert_array_equal(cv2.imdecode(np.frombuffer(image.read_bytes(),np.uint8),cv2.IMREAD_COLOR),frame)
    def test_timeout_extended_no_blind_click(self):
        self.assertEqual(REFILL_TIMEOUT,10.0)
        tick=[0.0];actions=[]
        def scan():return {} if not actions else {"inventory":(1,1),"storage":(2,2)}
        def wait(dt):tick[0]+=dt
        with self.assertRaisesRegex(RefillError,"right-side worm bait"):
            run_refill(scan,lambda k:actions.append(k),lambda p,n:actions.append((p,n)),lambda:None,wait,lambda _:None,clock=lambda:tick[0])
        self.assertGreaterEqual(tick[0],10.4);self.assertLess(tick[0],10.6);self.assertEqual(actions,["L"])
    def test_engine_debug_uses_last_frame_not_new_capture(self):
        e=main.Engine(DEFAULT.copy(),queue.Queue());e.keys=Mock()
        rect=dict(left=0,top=0,width=1360,height=768);cap=Mock();cap.grab.return_value=np.zeros((768,1360,4),np.uint8)
        vision=RefillVision()
        def fail(scan,*args):
            scan();raise RefillError("REFILL_TIMEOUT: right-side worm bait")
        with patch.object(main.U,"GetForegroundWindow",return_value=1),patch.object(main.U,"IsWindow",return_value=True),patch.object(main.U,"IsIconic",return_value=False),patch.object(main,"region",return_value=rect),patch.object(main,"run_refill",side_effect=fail),patch.object(main,"save_refill_debug",return_value=("debug.png","debug.json")) as save:
            with self.assertRaises(RefillError):e.refill_bait(cap,1,rect,vision,test=True)
            cap.grab.assert_called_once_with(rect);save.assert_called_once();self.assertEqual(save.call_args.args[0].shape,(768,1360,3))
            self.assertIn("bait",save.call_args.args[1]);e.keys.mouse.assert_not_called()
