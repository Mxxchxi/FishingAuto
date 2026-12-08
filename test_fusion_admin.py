import unittest,tempfile,os,pathlib,json,tkinter as tk,io
from unittest.mock import patch,Mock
SRC=pathlib.Path(__file__).with_name("admin_key_manager.py")
def row(i,name,status,days=30):
    return dict(id=str(i),key_hash=str(i)*64,note=name,revoked=status=="Revoked",duration_days=None if status=="Lifetime" else days,expires_at=None if status in ("Unused","Lifetime") else "2026-12-01T00:00:00Z" if status=="Expired" else "2027-01-01T00:00:00Z",hwid_hash=None if status=="Unused" else "a"*64,activated_at=None if status=="Unused" else "2026-11-01T00:00:00Z",last_seen=None)
ROWS=[row(1,"Zeta","Active"),row(2,"Alpha","Unused",7),row(3,"Bravo","Expired"),row(4,"Delta","Lifetime"),row(5,"Echo","Revoked"),row(6,"ชื่อทดสอบ","Active")]
class FusionAdminTests(unittest.TestCase):
    def load(self,dpi=100):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        key=pathlib.Path(tmp.name)/"adminkey.txt";key.write_text("mock-admin")
        r=tk.Tk();old_scale=float(r.tk.call("tk","scaling"));r.tk.call("tk","scaling",dpi/100*96/72)
        self.addCleanup(r.destroy)
        self.addCleanup(lambda:r.tk.call("tk","scaling",old_scale))
        def request(req,**kwargs):
            b=json.loads(req.data)
            if b["action"]=="login":return io.BytesIO(b'{"ok":true}')
            if b["action"]=="list":return io.BytesIO(json.dumps(dict(ok=True,server_time="2026-12-07T00:00:00Z",rows=ROWS)).encode())
            raise AssertionError("Unexpected request")
        ns={"__file__":str(SRC),"__name__":"mock_admin"}
        with patch.dict(os.environ,{"LOCALAPPDATA":tmp.name,"FISHINGAUTO_ADMIN_KEY_FILE":str(key)}),patch("tkinter.Tk",return_value=r),patch.object(r,"mainloop"),patch("urllib.request.urlopen",side_effect=request):
            exec(compile(SRC.read_text(encoding="utf-8"),str(SRC),"exec"),ns)
        r.update();return r,ns
    def test_stats_filter_sort_and_actions(self):
        r,n=self.load();tree=n["tree"]
        self.assertEqual(n["stat_vars"]["Total"].get(),"6");self.assertEqual(n["stat_vars"]["Active"].get(),"2")
        self.assertTrue(n["connected"]);self.assertTrue(all(b.instate(["disabled"]) for b in n["selected_buttons"]))
        tree.selection_set("1");r.update();self.assertTrue(all(b.instate(["!disabled"]) for b in n["selected_buttons"]))
        n["sort_by"]("name");self.assertEqual(tree.get_children()[0],"2");self.assertEqual(tree.selection(),("1",))
        n["sort_by"]("days");self.assertEqual(tree.get_children()[0],"2");self.assertEqual(tree.get_children()[-1],"4")
        n["status_filter"].set("Expired");r.update();self.assertEqual(tree.get_children(),("3",));self.assertTrue(all(b.instate(["disabled"]) for b in n["selected_buttons"]))
        n["status_filter"].set("All");n["search"].set("ชื่อ");self.assertEqual(tree.get_children(),("6",))
        n["set_connection"](False);self.assertTrue(n["generate_button"].instate(["disabled"]));self.assertIn("ERROR",n["connection_text"].get())
    def test_preview_contract(self):
        r,n=self.load();n["tree"].selection_set("1")
        n["ask_days"]=Mock(return_value=15);n["api"]=Mock(return_value={"before_days":30,"after_days":45,"before_expiry":None,"after_expiry":None,"token":"token"})
        with patch("tkinter.messagebox.askyesno",return_value=False):n["adjustment"]("delta",-1)
        n["api"].assert_called_once_with("adjust_preview",id="1",mode="delta",days=-15)
    def test_1360x768_widgets(self):
        from adaptive_display import Display
        from responsive_ui import reveal
        for dpi in (100,125,150,175,200):
            display=Display(0,0,1360,768-round(40*dpi/100),round(96*dpi/100))
            with patch("adaptive_display.monitor_info",return_value=display):
                r,n=self.load(dpi)
                r.update()
                canvas=n["admin_surface"].canvas
                widgets=n["selected_buttons"]+[n["generate_button"],n["import_button"]]+n["stat_cards"]+n["bar_widgets"]+n["filter_widgets"]+[n["tree"]]
                for w in widgets:
                    reveal(canvas,w)
                    self.assertTrue(w.winfo_ismapped(),(dpi,str(w)))
                    self.assertGreater(w.winfo_width(),1,(dpi,str(w)))
                    self.assertGreater(w.winfo_height(),1,(dpi,str(w)))
                    self.assertGreaterEqual(w.winfo_rootx(),canvas.winfo_rootx()-3,(dpi,str(w)))
                    self.assertLessEqual(w.winfo_rootx()+w.winfo_width(),canvas.winfo_rootx()+canvas.winfo_width()+3,(dpi,str(w)))
                    self.assertGreaterEqual(w.winfo_rooty(),canvas.winfo_rooty()-3,(dpi,str(w)))
                    self.assertLessEqual(w.winfo_rooty()+w.winfo_height(),canvas.winfo_rooty()+canvas.winfo_height()+3,(dpi,str(w)))
    def test_layout_dpi_matrix(self):
        for dpi in (100,125,150):
            r,n=self.load(dpi)
            for size in ("960x640","1180x720","1280x800","1600x900"):
                r.geometry(size);r.update()
                for k in ("header","stats","bar","filters","actions","footer"):
                    w=n[k];self.assertTrue(w.winfo_ismapped(),(dpi,size,k))
                    self.assertLessEqual(w.winfo_rooty()+w.winfo_height(),r.winfo_rooty()+r.winfo_height()+2,(dpi,size,k))
                self.assertGreater(n["tree"].winfo_height(),60,(dpi,size))
                for w in n["selected_buttons"]+[n["generate_button"],n["import_button"]]:
                    self.assertTrue(w.winfo_ismapped(),(dpi,size,w.cget("text")))
                    self.assertLessEqual(w.winfo_rootx()+w.winfo_width(),r.winfo_rootx()+r.winfo_width()+2,(dpi,size,w.cget("text")))
