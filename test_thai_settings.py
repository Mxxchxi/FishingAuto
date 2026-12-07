import unittest, tkinter as tk
from tkinter import font as tkfont
from unittest.mock import patch
from main import App
from pro_settings import META,KEYS
class ThaiSettingsTests(unittest.TestCase):
    def test_all_descriptions_thai(self):
        self.assertEqual(len(KEYS),12)
        for k in KEYS:
            name,desc,*_=META[k]
            self.assertTrue(name.isascii(),k)
            self.assertTrue(any("\u0e00"<=c<="\u0e7f" for c in desc),k)
    def test_thai_font_layout(self):
        original=tk.Tk
        for dpi in (100,125,150):
            def factory(*args,**kwargs):
                r=original(*args,**kwargs);r._original_scaling=float(r.tk.call("tk","scaling"));r.tk.call("tk","scaling",dpi/100*96/72);return r
            with patch.object(tk,"Tk",side_effect=factory):a=App()
            try:
                a.tabs.select(a.tuning_page);p=a.pro_settings
                for size in ("920x740","1060x760","1280x800"):
                    a.root.geometry(size);a.root.update()
                    for k in KEYS:
                        p.select(k);a.root.update()
                        self.assertEqual(p.desc.get(),META[k][1])
                        f=tkfont.Font(root=a.root,font=p.description.cget("font"))
                        self.assertGreater(f.measure("ภาษาไทย"),0)
                        self.assertLessEqual(p.description.winfo_width(),p.right.winfo_width(),(dpi,size,k))
                        self.assertTrue(p.footer.winfo_ismapped())
            finally:
                a.root.tk.call("tk","scaling",a.root._original_scaling)
                a.root.destroy()
