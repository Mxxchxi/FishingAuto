import unittest
from session_metrics import format_metrics,overlay_rect
from settings import DEFAULT,validate
from detector import Detector
import numpy as np
from unittest.mock import patch
class V111Tests(unittest.TestCase):
    def test_stats(self):
        self.assertEqual(format_metrics(31,0,5,681)[-2:],("21.97s","163.9"))
        self.assertEqual(format_metrics(0,0,0,0)[-2:],("--","--"))
    def test_corners(self):
        r=dict(left=-100,top=40,width=1000,height=600)
        self.assertEqual(overlay_rect(r,480,180,"Top Left"),(-92,48,480,180))
        self.assertEqual(overlay_rect(r,480,180,"Bottom Right"),(412,452,480,180))
    def test_fish_threshold(self):
        self.assertEqual(DEFAULT["fish_threshold"],.75)
        for value in (.1,1.):self.assertEqual(validate({"fish_threshold":value})["fish_threshold"],value)
        f=np.zeros((1080,1920,3),dtype=np.uint8)
        f[400:405,1240:1257]=255
        d=Detector({"fish_threshold":.75})
        with patch.object(d,"match",return_value=1.):
            self.assertIsNotNone(d.detect(f)["fish"])
        d.cfg["fish_threshold"]=1.
        with patch.object(d,"match",return_value=1.):
            self.assertIsNone(d.detect(f)["fish"])
