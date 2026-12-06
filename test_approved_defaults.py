import unittest
from settings import DEFAULT
from approved_defaults import APPROVED,HIDDEN
class ApprovedDefaultsTests(unittest.TestCase):
    def test_defaults(self):
        for key,value in APPROVED.items():self.assertEqual(DEFAULT[key],value,key)
    def test_hidden_retained(self):
        self.assertEqual(len(HIDDEN),16)
        self.assertTrue(HIDDEN<=DEFAULT.keys())
