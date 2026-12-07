"""FHD-only refill contract; UI and original fishing detector remain independent."""
import unittest,queue,tempfile
from pathlib import Path
from unittest.mock import Mock,patch
import numpy as np
import cv2
from bait_refill import RefillVision,RefillError,require_refill_fhd,is_refill_fhd,physical_point,RefillSchedule
from refill_preview import analyze_image
from settings import DEFAULT
import main

class FHDRefillTests(unittest.TestCase):
    def test_strict_client_size(self):
        require_refill_fhd(1920,1080)
        for w,h in ((1360,768),(1280,720),(2560,1440),(1922,1112),(1920,1079)):
            with self.assertRaisesRegex(RefillError,"REFILL_FHD_REQUIRED"):require_refill_fhd(w,h)
            self.assertFalse(is_refill_fhd(dict(width=w,height=h)))
    def test_detector_refuses_non_fhd(self):
        for w,h in ((960,540),(1360,768),(1920,1079),(2560,1440)):
            with self.assertRaisesRegex(RefillError,"REFILL_FHD_REQUIRED"):
                RefillVision().scan(np.zeros((h,w,3),np.uint8))
    def test_live_test_non_fhd_no_input(self):
        e=main.Engine(DEFAULT.copy(),queue.Queue());e.keys=Mock();e.stop=Mock()
        e.stop.is_set.return_value=False;e.stop.wait.return_value=False
        with patch.object(main,"find_refill_window",return_value=1),patch.object(main,"focus_refill_window"),patch.object(main.U,"GetForegroundWindow",return_value=1),patch.object(main.U,"IsWindow",return_value=True),patch.object(main.U,"IsIconic",return_value=False),patch.object(main,"window_title",return_value="FiveM"),patch.object(main,"region",return_value=dict(left=0,top=0,width=1360,height=768)),patch.object(e,"refill_bait") as refill:
            e.run_refill_test();refill.assert_not_called();e.keys.key.assert_not_called();e.keys.mouse.assert_not_called()
        self.assertTrue(any(k=="error" and "REFILL_FHD_REQUIRED" in v for k,v in list(e.events.queue)))
    def test_direct_refill_non_fhd_no_input(self):
        e=main.Engine(DEFAULT.copy(),queue.Queue());e.keys=Mock();cap=Mock()
        with self.assertRaisesRegex(RefillError,"REFILL_FHD_REQUIRED"):
            e.refill_bait(cap,1,dict(left=0,top=0,width=1360,height=768),RefillVision(),test=True)
        e.keys.key.assert_not_called();e.keys.send.assert_not_called();e.keys.mouse.assert_not_called();cap.grab.assert_not_called()
    def test_resolution_change_during_refill(self):
        e=main.Engine(DEFAULT.copy(),queue.Queue());e.keys=Mock();cap=Mock()
        rect=dict(left=0,top=0,width=1920,height=1080)
        with patch.object(main.U,"GetForegroundWindow",return_value=1),patch.object(main.U,"IsWindow",return_value=True),patch.object(main.U,"IsIconic",return_value=False),patch.object(main,"region",return_value=dict(left=0,top=0,width=1360,height=768)):
            with self.assertRaisesRegex(RefillError,"REFILL_FHD_REQUIRED"):e.refill_bait(cap,1,rect,RefillVision(),test=True)
        cap.grab.assert_not_called();e.keys.mouse.assert_not_called();e.keys.key.assert_not_called()
    def test_preview_crop_explicit_and_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"sample.png"
            p.write_bytes(cv2.imencode(".png",np.zeros((1112,1922,3),np.uint8))[1].tobytes())
            with self.assertRaisesRegex(RefillError,"REFILL_FHD_REQUIRED"):analyze_image(p)
            f,_,_=analyze_image(p,True);self.assertEqual(f.shape,(1080,1920,3))
            p.write_bytes(cv2.imencode(".png",np.zeros((768,1360,3),np.uint8))[1].tobytes())
            with self.assertRaisesRegex(RefillError,"REFILL_FHD_REQUIRED"):analyze_image(p)
    def test_defer_preserves_pending_schedule(self):
        r=RefillSchedule(dict(DEFAULT,auto_refill_bait=True,dry_run=False,refill_rounds=1),0)
        r.completed(1);r.interrupt();self.assertTrue(r.due);self.assertFalse(r.safe);self.assertFalse(r.ready("idle",False,2))
        r.completed(3);self.assertFalse(r.ready("idle",False,4));self.assertTrue(r.ready("idle",False,4.5))
    def test_fhd_coordinate_mapping(self):
        self.assertEqual(physical_point(dict(left=-1920,top=20,width=1920,height=1080),(500,150)),(-920,320))
