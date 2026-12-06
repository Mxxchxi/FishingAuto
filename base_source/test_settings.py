import unittest
from settings import DEFAULT, RANGES, validate
from controls import Keys, BiteGate
from test_controls import FakeUser32
class SettingsTests(unittest.TestCase):
    def test_defaults(self):self.assertEqual(validate({}),DEFAULT)
    def test_bounds(self):
        for k,(lo,hi) in RANGES.items():
            for v in (lo,hi):self.assertEqual(validate({k:v})[k],v)
    def test_invalid(self):
        for k,(lo,hi) in RANGES.items():
            for v in (lo-1,hi+1):
                with self.assertRaises(ValueError):validate({k:v})
    def test_nonfinite(self):
        with self.assertRaises(ValueError):validate({'prediction':'nan'})
    def test_legacy(self):self.assertEqual(validate({'fps':60,'deadband':12,'prediction':.09})['hook_ms'],100)
    def test_tap_duration(self):
        durations=[];k=Keys(FakeUser32(),sleep=durations.append);k.tap('LMB',.15);k.tap('E',.06);self.assertEqual(durations,[.15,.06])
    def test_custom_rearm(self):
        g=BiteGate(2);g.claim();g.update('wait',0);g.update('wait',1);self.assertFalse(g.claim());g.update('wait',2);self.assertTrue(g.claim())
if __name__=='__main__':unittest.main()
