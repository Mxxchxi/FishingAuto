import unittest, tempfile, os
from unittest.mock import patch
from adaptive_display import Display
from responsive_ui import reveal
from main import App
def bounds(widget):
    return (widget.winfo_rootx(),widget.winfo_rooty(),widget.winfo_rootx()+widget.winfo_width(),widget.winfo_rooty()+widget.winfo_height())
def inside(a,b,tol=3):
    x,y,r,d=bounds(a);xx,yy,rr,dd=bounds(b)
    return a.winfo_ismapped() and x>=xx-tol and y>=yy-tol and r<=rr+tol and d<=dd+tol and r>x and d>y
class SmallScreenUserTests(unittest.TestCase):
    def test_1360x768_widgets(self):
        for scale in (100,125,150,175,200):
            display=Display(0,0,1360,768-round(40*scale/100),round(96*scale/100))
            with self.subTest(scale=scale),tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{"LOCALAPPDATA":tmp}),patch("adaptive_display.monitor_info",return_value=display):
                a=App()
                try:
                    a.root.update()
                    a.license_value.set("36500d 23h 59m 59s");a.license_expiry.set("07 Jan 2027 12:34:56 ICT")
                    a.root.update()
                    for w in (a.start_button,a.global_save,a.license_panel,a.license_refresh,a.state_label):
                        self.assertTrue(inside(w,a.header_actions),(scale,str(w),bounds(w),bounds(a.header_actions)))
                    for page,surface,widgets in (
                        (a.dashboard_page,a.dash_scroll,[a.preview,*a.quick_switches.values()]),
                        (a.overlay_page,a.overlay_scroll,[a.game_switch,*a.overlay_checks,a.test_button,*a.corner_buttons.values(),a.opacity_scale])):
                        a.tabs.select(page);a.root.update()
                        for w in widgets:
                            reveal(surface.canvas,w)
                            self.assertTrue(inside(w,surface.canvas),(scale,str(w),bounds(w),bounds(surface.canvas)))
                    a.tabs.select(a.tuning_page);a.root.update();p=a.pro_settings
                    for w in (*p.entries.values(),*p.group_buttons,p.scale,p.minus,p.plus,p.single_reset,p.reference):
                        reveal(p.canvas,w)
                        self.assertTrue(inside(w,p.canvas),(scale,str(w),bounds(w),bounds(p.canvas)))
                    for w in (p.save_button,p.discard_button,p.reset_button):
                        self.assertTrue(inside(w,p.footer),(scale,str(w)))
                    a.tabs.select(a.tabs.tabs()[-1]);a.root.update();self.assertTrue(inside(a.log,a.root))
                finally:a.root.tk.call("tk","scaling",96/72);a.root.destroy()
