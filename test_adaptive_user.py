import unittest,ctypes as C,tempfile,os
from unittest.mock import patch,Mock
from adaptive_display import Display
from main import App,region
import main
class AdaptiveUserTests(unittest.TestCase):
    def test_physical_region_negative_origin(self):
        def client(h,r):
            r._obj.left=0;r._obj.top=0;r._obj.right=1920;r._obj.bottom=1080;return 1
        def screen(h,p):
            p._obj.x-=1920;p._obj.y+=125;return 1
        with patch.object(main.U,"GetClientRect",side_effect=client),patch.object(main.U,"ClientToScreen",side_effect=screen):
            self.assertEqual(region(1),dict(left=-1920,top=125,width=1920,height=1080))
    def test_user_monitor_transition(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{"LOCALAPPDATA":tmp}):
            a=App()
            try:
                a.root.geometry("1060x760");a.root.update()
                for dpi in (96,120,144,168,192,216,240,288):
                    # Simulated monitor DPI; actual physical monitor is not changed.
                    a.display_layout.refresh(Display(0,0,3840,2160,dpi),force=True)
                    a.tabs.select(a.tuning_page);a.root.update()
                    self.assertTrue(a.start_button.winfo_ismapped())
                    self.assertTrue(a.pro_settings.footer.winfo_ismapped())
                    self.assertTrue(a.license_panel.winfo_ismapped())
                    self.assertGreater(a.pro_settings.canvas.winfo_height(),60)
                a.root.geometry("900x600");a.display_layout.refresh(Display(0,0,1366,720,144),force=True);a.root.update()
                self.assertTrue(a.pro_settings.footer.winfo_ismapped())
                self.assertGreater(a.pro_settings.canvas.winfo_height(),60)
            finally:
                a.root.tk.call("tk","scaling",96/72);a.root.destroy()
