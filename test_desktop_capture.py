import ctypes as C
import unittest
from unittest.mock import Mock
from desktop_capture import DesktopCapture, SRCCOPY

class CaptureTests(unittest.TestCase):
    def test_grab_uses_srccopy_and_independent_buffer(self):
        c=DesktopCapture.__new__(DesktopCapture)
        c.g=Mock();c.src=11;c.mem=22;c.size=(2,2)
        buf=(C.c_ubyte*16)(*range(16));c.bits=C.addressof(buf)
        frame=c.grab(dict(left=-200,top=45,width=2,height=2))
        c.g.BitBlt.assert_called_once_with(22,0,0,2,2,11,-200,45,0x00CC0020)
        self.assertEqual(SRCCOPY&0x40000000,0)
        self.assertEqual(frame.shape,(2,2,4))
        buf[0]=99
        self.assertEqual(frame[0,0,0],0)
    def test_failed_capture_never_returns_stale_data(self):
        c=DesktopCapture.__new__(DesktopCapture)
        c.g=Mock();c.g.BitBlt.return_value=False;c.src=11;c.mem=22;c.size=(2,2)
        with self.assertRaises(RuntimeError):c.grab(dict(left=0,top=0,width=2,height=2))
