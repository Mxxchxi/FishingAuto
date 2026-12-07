"""FHD synthetic replay using compact modal reference patches.
Input functions are mocks; real screenshots are checked separately offline.
"""
import base64,zlib,unittest
from unittest.mock import Mock
import numpy as np
import cv2
from bait_refill import RefillVision,run_refill,RefillError,THRESHOLDS,COMPACT_ROIS
from compact_modal_templates import MODAL_ROIS
BEFORE=np.frombuffer(zlib.decompress(base64.b64decode("eNqTkEADMhJUAgpIAGKoCQJY6IBFDJCAigRNgQxhERkFAC43HGE=")),np.uint8).reshape(15,18)
POSITIONS={"inventory":(127,81),"storage":(485,80),"bait":(504,131),"take":(382,208),"modal_bait":(397,251),"max":(551,248),"confirm":(511,317),"maxed":(560,284)}
MODAL={"take","modal_bait","max","confirm"}
class CompactModalTests(unittest.TestCase):
    def setUp(self):self.v=RefillVision()
    def frame(self,state="before",missing=(),offset=(0,0)):
        img=np.full((540,960),24,np.uint8)
        if state=="closed":return cv2.cvtColor(cv2.resize(img,(1920,1080)),cv2.COLOR_GRAY2BGR)
        names=["inventory","storage","bait"]
        if state in ("before","after"):names+=["take","modal_bait","max","confirm","maxed"]
        for k in names:
            if k in missing:continue
            t=BEFORE if k=="maxed" and state=="before" else self.v.compact_templates[k]
            x,y=POSITIONS[k]
            if k in MODAL_ROIS:x+=offset[0];y+=offset[1]
            img[y:y+t.shape[0],x:x+t.shape[1]]=t
        return cv2.cvtColor(cv2.resize(img,(1920,1080),interpolation=cv2.INTER_NEAREST),cv2.COLOR_GRAY2BGR)
    def test_before_and_after(self):
        for state in ("before","after"):
            h=self.v.scan(self.frame(state))
            self.assertEqual(self.v.profile,"compact")
            self.assertTrue(MODAL<=h.keys(),self.v.last_scores)
            self.assertEqual("maxed" in h,state=="after",self.v.last_scores)
            self.assertEqual(h["max"],(562,255));self.assertEqual(h["confirm"],(530,324))
    def test_no_modal_when_trunk_only(self):
        h=self.v.scan(self.frame("trunk"))
        self.assertTrue({"inventory","storage","bait"}<=h.keys())
        self.assertFalse(MODAL&h.keys());self.assertNotIn("maxed",h)
    def test_small_modal_shift(self):
        h=self.v.scan(self.frame("after",offset=(3,-2)))
        self.assertTrue(MODAL|{"maxed"}<=h.keys())
        self.assertEqual(h["max"],(565,253));self.assertEqual(h["confirm"],(533,322))
    def test_mock_full_sequence(self):
        frames=[self.frame("closed")]+[self.frame("trunk")]*7+[self.frame("before")]*2+[self.frame("after")]*2+[self.frame("trunk",missing=("bait",))]*2+[self.frame("closed")]*2
        actions=[]
        self.assertTrue(run_refill(lambda:self.v.scan(frames.pop(0)),lambda k:actions.append(k),lambda p,n:actions.append((p,n)),Mock(),Mock(),Mock()))
        self.assertEqual(actions,["L",((518,148),2),((562,255),1),((530,324),1),"ESC"])
    def test_no_confirm_without_verified_slider(self):
        for missing in ((),("modal_bait",),("confirm",)):
            frames=[self.frame("closed")]+[self.frame("trunk")]*7+[self.frame("before",missing=missing)]
            tick=[0.];actions=[]
            def scan():return self.v.scan(frames.pop(0) if len(frames)>1 else frames[0])
            def wait(dt):tick[0]+=dt
            with self.assertRaises(RefillError):run_refill(scan,lambda k:actions.append(k),lambda p,n:actions.append((p,n)),Mock(),wait,Mock(),clock=lambda:tick[0],timeout=1)
            self.assertNotIn(((530,324),1),actions);self.assertNotIn("ESC",actions)
    def test_thresholds_and_roi_contract(self):
        self.v.scan(self.frame("after"))
        for k,r in MODAL_ROIS.items():
            self.assertEqual(COMPACT_ROIS[k],r);self.assertEqual(self.v.last_scores[k]["threshold"],THRESHOLDS[k])
