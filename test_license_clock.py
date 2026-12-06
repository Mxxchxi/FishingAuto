import unittest
from license_clock import LicenseClock
from main import App
class LicenseTests(unittest.TestCase):
    def test_countdown_and_renew(self):
        t=[100.0];c=LicenseClock(lambda:t[0]);r={"server_time":"2026-12-01T00:00:00Z","expires_at":"2026-12-02T00:00:00Z"}
        c.sync(r);self.assertEqual(c.remaining(),86400);t[0]+=61;self.assertEqual(c.remaining(),86339)
        self.assertEqual(c.display()[0],"00d 23h 58m 59s")
        t[0]+=86400;self.assertEqual(c.remaining(),0)
        r["expires_at"]="2026-12-03T00:00:00Z";c.sync(r);self.assertEqual(c.remaining(),172800)
        r["expires_at"]=None;c.sync(r);self.assertIsNone(c.remaining());self.assertEqual(c.display()[0],"LIFETIME")
    def test_missing_server_time(self):
        with self.assertRaises(KeyError):LicenseClock().sync({"expires_at":None})
    def test_header(self):
        a=App()
        try:
            a.license_value.set("30d 23h 59m 59s");a.license_expiry.set("07 Jan 2027 12:34:56 ICT")
            for size in ("920x740","1060x760","1280x800"):
                a.root.geometry(size);a.root.update()
                self.assertTrue(a.license_panel.winfo_ismapped(),size)
                self.assertGreater(a.license_panel.winfo_width(),100,size)
                self.assertLess(a.license_panel.winfo_rootx(),a.start_button.winfo_rootx(),size)
            a.license_allowed=False;a.toggle();self.assertIsNone(a.worker)
        finally:a.root.destroy()
