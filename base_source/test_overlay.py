import unittest
import cv2
import numpy as np
from overlay import geometry, captured_overlay, TUBE, TUBE_COLOR, BAR_COLOR, FISH_COLOR, DEADBAND_COLOR
from settings import DEFAULT, validate

class OverlayTests(unittest.TestCase):
    def test_native_geometry(self):
        g=geometry(dict(left=100,top=80,width=1920,height=1080),dict(fish=480,bar=(430,530)),12)
        self.assertEqual(g['tube'],TUBE)
        self.assertEqual(g['bar'],(1224,430,1298,530))
        self.assertEqual(g['fish'],(1251,470,1271,490))
        self.assertEqual(g['deadband'],(1224,468,1298,492))
    def test_scale(self):
        g=geometry(dict(left=-1920,top=0,width=960,height=540),dict(fish=480,bar=(430,530)),12)
        self.assertEqual(g['tube'],(610,132,652,402));self.assertEqual(g['fish'],(625,235,635,245))
    def test_missing(self):
        g=geometry(dict(width=1920,height=1080),dict(fish=None,bar=None),12)
        self.assertIsNone(g['fish']);self.assertIsNone(g['bar']);self.assertIsNone(g['deadband'])
    def test_deadband_clamp(self):
        g=geometry(dict(width=1920,height=1080),dict(fish=300,bar=(295,380)),200)
        self.assertEqual(g['deadband'][1],265)
    def test_clean_capture(self):
        self.assertFalse(captured_overlay(np.zeros((1080,1920,3),np.uint8)))
    def test_feedback(self):
        for color in (TUBE_COLOR,BAR_COLOR,FISH_COLOR,DEADBAND_COLOR):
            f=np.zeros((1080,1920,3),np.uint8)
            bgr=tuple(int(color[i:i+2],16) for i in (5,3,1));cv2.rectangle(f,(1224,300),(1298,400),bgr,2)
            self.assertTrue(captured_overlay(f))
    def test_old_config(self):
        self.assertTrue(validate({'fps':60})['show_overlay']);self.assertFalse(validate({'show_overlay':False})['show_overlay'])
