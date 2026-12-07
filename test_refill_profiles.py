import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
import cv2
from bait_refill import RefillVision,ROIS,COMPACT_ROIS,THRESHOLDS
from refill_preview import analyze_image,annotated_preview

class ProfileTests(unittest.TestCase):
    def fixture(self,profile="compact",bait=True,player=True):
        v=RefillVision()
        a=np.zeros((540,960),np.uint8)
        t=v.compact_templates if profile=="compact" else v.templates
        pts={"inventory":(127,81),"storage":(485,80),"bait":(504,131)} if profile=="compact" else {"inventory":(180,115),"storage":(685,113),"bait":(711,185)}
        for k,(x,y) in pts.items():
            if k=="bait" and not bait:continue
            p=t[k];a[y:y+p.shape[0],x:x+p.shape[1]]=p
        if player:
            p=t["bait"];a[210:210+p.shape[0],200:200+p.shape[1]]=p
        return cv2.cvtColor(a,cv2.COLOR_GRAY2BGR)
    def test_both_profiles_fhd(self):
        for profile in ("legacy","compact"):
            for size in ((1920,1080),):
                v=RefillVision();hits=v.scan(cv2.resize(self.fixture(profile),size))
                self.assertEqual(v.profile,profile,(size,v.last_scores))
                self.assertTrue({"inventory","storage","bait"}<=hits.keys(),(profile,size,v.last_scores))
                self.assertGreaterEqual(hits["bait"][0],COMPACT_ROIS["bait"][0] if profile=="compact" else ROIS["bait"][0])
    def test_player_only_not_selected(self):
        for profile in ("legacy","compact"):
            v=RefillVision();hits=v.scan(cv2.resize(self.fixture(profile,bait=False),(1920,1080)))
            self.assertEqual(v.profile,profile);self.assertNotIn("bait",hits)
    def test_unverified_profile_no_bait(self):
        v=RefillVision();a=self.fixture()
        a[:114]=0
        self.assertNotIn("bait",v.scan(cv2.resize(a,(1920,1080))));self.assertEqual(v.profile,"unverified")
    def test_ambiguous_profile_no_bait_or_storage(self):
        v=RefillVision();a=self.fixture("legacy");b=self.fixture("compact")
        a[:110]=np.maximum(a[:110],b[:110])
        # Legacy inventory begins at y=115, so keep both pairs.
        hits=v.scan(cv2.resize(a,(1920,1080)))
        self.assertEqual(v.profile,"ambiguous");self.assertNotIn("bait",hits);self.assertNotIn("storage",hits)
    def test_thresholds_unchanged(self):
        v=RefillVision();v.scan(cv2.resize(self.fixture(),(1920,1080)))
        for k,d in v.last_scores.items():self.assertEqual(d["threshold"],THRESHOLDS[k])
    def test_offline_preview_unicode_and_window_crop(self):
        frame=cv2.resize(self.fixture(),(1920,1080))
        window=np.zeros((1112,1922,3),np.uint8);window[31:1111,1:1921]=frame
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"ตัวอย่าง.png";path.write_bytes(cv2.imencode(".png",window)[1].tobytes())
            a,v,hits=analyze_image(path,True);self.assertEqual(a.shape,frame.shape)
            self.assertIn("bait",hits);self.assertEqual(v.profile,"compact")
            out=annotated_preview(a,v,hits);self.assertEqual(out.shape,(540,960,3))
            self.assertFalse(np.array_equal(out,cv2.resize(a,(960,540))))
            path.write_bytes(b"invalid")
            with self.assertRaises(ValueError):analyze_image(path)
