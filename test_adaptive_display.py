import unittest,tempfile,pathlib
from adaptive_display import Display,fit_rect,initial_size,client_limit,ui_ratio,read_bounds,write_bounds
class AdaptiveTests(unittest.TestCase):
    def test_resolution_scale_matrix(self):
        for w,h in ((1280,720),(1366,768),(1920,1080),(2560,1440),(3440,1440),(3840,2160)):
            for scale in (100,125,150,175,200,225,250,300):
                d=Display(0,0,w,h-40,round(96*scale/100))
                for base in ((1060,760),(1180,720)):
                    size=initial_size(d,base);mw,mh=client_limit(d)
                    self.assertLessEqual(size[0],mw);self.assertLessEqual(size[1],mh)
                    self.assertLessEqual(ui_ratio(d,size,base),scale/100+.001)
                    self.assertGreaterEqual(ui_ratio(d,size,base),.60)
    def test_negative_monitor_and_taskbar(self):
        left=Display(-2560,-200,0,1200,144)
        self.assertEqual(fit_rect(left,(-2700,-300,2800,1600)),(-2560,-200,2560,1400))
        right=Display(1920,0,5760,2100,288)
        self.assertEqual(fit_rect(right,(5600,2000,1000,800)),(4760,1300,1000,800))
    def test_saved_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"window_bounds.json"
            self.assertIsNone(read_bounds(p));write_bounds(p,(-2000,20,1100,700));self.assertEqual(read_bounds(p),(-2000,20,1100,700))
            p.write_text('{"bounds":[0,0,-1,10]}');self.assertIsNone(read_bounds(p))
    def test_compact_ratio(self):
        d=Display(0,0,1366,720,144)
        self.assertLess(ui_ratio(d,initial_size(d,(1060,760)),(1060,760)),1)
        self.assertEqual(ui_ratio(Display(0,0,3840,2160,288),(3180,2280),(1060,760)),3)
