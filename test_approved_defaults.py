import unittest
from settings import DEFAULT
from approved_defaults import APPROVED,HIDDEN,apply
class ApprovedDefaultsTests(unittest.TestCase):
    def test_defaults(self):
        for key,value in APPROVED.items():self.assertEqual(DEFAULT[key],value,key)
    def test_hidden_retained(self):
        self.assertEqual(len(HIDDEN),16)
        self.assertTrue(HIDDEN<=DEFAULT.keys())

    def test_preserves_numeric_types(self):
        sample=APPROVED.copy()
        sample["restart_delay"]=2.0
        sample["timeout"]=30.0
        sample["fps"]=60
        apply(sample)
        self.assertIs(type(sample["restart_delay"]),float)
        self.assertIs(type(sample["timeout"]),float)
        self.assertIs(type(sample["fps"]),int)
        self.assertEqual(sample["restart_delay"],12.0)
