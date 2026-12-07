import os,tempfile,unittest
from unittest.mock import patch
from appearance import THEMES,translate,palette,contrast,readable
class AppearanceTests(unittest.TestCase):
    def test_translation_fallback(self):
        self.assertEqual(translate("Settings","TH"),"ตั้งค่า")
        self.assertEqual(translate("REFILL_TIMEOUT: details","TH"),"REFILL_TIMEOUT: details")
        self.assertEqual(translate("ชื่อหน้าต่างที่โปรแกรมใช้ค้นหาเกม","EN"),"Window title used to locate the game.")
    def test_theme_contrast(self):
        for name,colors in THEMES.items():
            self.assertGreaterEqual(contrast(colors[4],colors[1]),4.5,name)
            for color in (colors[7],"#000000","#ffffff"):
                self.assertGreaterEqual(contrast(readable(color),color),4.5)
    def test_live_switch_and_persistence(self):
        from main import App
        with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{"LOCALAPPDATA":t}):
            a=App()
            try:
                before=a.cfg.copy();m=a.appearance
                self.assertIs(m.panel.master,a.theme_page)
                a.tabs.select(a.theme_page);a.root.update()
                self.assertTrue(m.panel.winfo_ismapped())
                self.assertTrue(a.language_button.winfo_ismapped())
                self.assertEqual(a.language_button.cget("text"),"TH")
                a.language_button.invoke()
                self.assertEqual(m.language,"TH")
                self.assertEqual(a.language_button.cget("text"),"EN")
                m.change(theme="Light",accent="#228844")
                self.assertEqual(a.tabs.tab(a.tuning_page,"text"),"ตั้งค่า")
                self.assertEqual(a.tabs.tab(a.theme_page,"text"),"ธีม")
                self.assertEqual(a.engine_state.get(),"STOPPED")
                self.assertEqual(a.root.cget("bg"),THEMES["Light"][0])
                self.assertEqual(a.cfg,before)
                for theme in THEMES:m.change(theme=theme,persist=False);a.root.update()
                a.language_button.invoke()
                self.assertEqual(m.language,"EN")
                self.assertEqual(a.language_button.cget("text"),"TH")
                m.change(theme="Ocean Blue",accent="#228844")
                self.assertEqual(a.tabs.tab(a.tuning_page,"text"),"Settings")
                self.assertEqual(a.tabs.tab(a.theme_page,"text"),"Theme")
            finally:a.root.destroy()
            b=App()
            try:self.assertEqual((b.appearance.language,b.appearance.theme,b.appearance.accent),("EN","Ocean Blue","#228844"))
            finally:b.root.destroy()
