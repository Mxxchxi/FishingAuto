"""Developer-only manual capture from the real V1.13 Windows GUI.
No license key or server activation is used. This script is never packaged.
Actual EXE startup prompt is captured separately; the full UI is the same
regression-tested source, not a mocked UI or a licensed game session.
"""
import os,sys,tempfile,time,subprocess,ctypes
from ctypes import wintypes as W
from pathlib import Path
from PIL import Image,ImageGrab,ImageDraw,ImageFont,ImageStat
SOURCE=Path(sys.argv[1]).resolve();PACKAGE=Path(sys.argv[2]).resolve()
DOCS=PACKAGE/"docs";DOCS.mkdir(parents=True,exist_ok=True)
IMAGES=DOCS/"images";IMAGES.mkdir(exist_ok=True)
sys.path.insert(0,str(SOURCE))
from release_version import VERSION
FONT=Path(os.environ["WINDIR"])/"Fonts"/"tahoma.ttf"
BOLD=Path(os.environ["WINDIR"])/"Fonts"/"tahomabd.ttf"
def font(size,bold=False):
    return ImageFont.truetype(str(BOLD if bold else FONT),size)
U=ctypes.WinDLL("user32",use_last_error=True)
U.GetWindowThreadProcessId.argtypes=[W.HWND,ctypes.POINTER(W.DWORD)]
U.GetWindowRect.argtypes=[W.HWND,ctypes.POINTER(W.RECT)]
U.GetWindowTextLengthW.argtypes=[W.HWND]
U.GetWindowTextW.argtypes=[W.HWND,W.LPWSTR,ctypes.c_int]
U.IsWindowVisible.argtypes=[W.HWND]
U.SetForegroundWindow.argtypes=[W.HWND]
U.PostMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM]
def grab(rect):
    img=ImageGrab.grab(bbox=rect,all_screens=True).convert("RGB")
    if min(img.size)<100 or max(ImageStat.Stat(img).stddev)<8:raise RuntimeError("Actual Windows screenshot is empty or uniform")
    return img
def startup_capture(env):
    """Capture the actual frozen EXE at the license dialog; cancel, never activate."""
    proc=subprocess.Popen([str(PACKAGE/"FishingAuto.exe")],cwd=PACKAGE,env=env)
    try:
        deadline=time.monotonic()+40
        while time.monotonic()<deadline:
            if proc.poll() is not None:raise RuntimeError("EXE exited before showing license dialog")
            found=[]
            @ctypes.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
            def visit(h,_):
                pid=W.DWORD();U.GetWindowThreadProcessId(h,ctypes.byref(pid))
                if pid.value==proc.pid and U.IsWindowVisible(h):
                    n=U.GetWindowTextLengthW(h);b=ctypes.create_unicode_buffer(n+1);U.GetWindowTextW(h,b,n+1)
                    if b.value=="FishingAuto":found.append(h)
                return True
            U.EnumWindows(visit,0)
            if found:
                hwnd=found[0];U.SetForegroundWindow(hwnd);time.sleep(.6)
                rect=W.RECT()
                if not U.GetWindowRect(hwnd,ctypes.byref(rect)):raise RuntimeError("Cannot read license dialog rectangle")
                image=grab((rect.left,rect.top,rect.right,rect.bottom))
                image.save(IMAGES/"EXE_FirstLaunch.png")
                U.PostMessageW(hwnd,0x0010,0,0)
                if proc.wait(timeout=15)!=0:raise RuntimeError("EXE license-dialog cancellation failed")
                return image
            time.sleep(.25)
        raise RuntimeError("Actual EXE license dialog did not appear")
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
def annotate(img,rects):
    img=img.copy();d=ImageDraw.Draw(img)
    for i,(x,y,r,b) in enumerate(rects,1):
        if not (0<=x<r<=img.width and 0<=y<b<=img.height):continue
        d.rectangle((x,y,r-1,b-1),outline="#facc15",width=3)
        cx=min(img.width-15,max(15,x+12));cy=max(14,y-17)
        d.line((cx,cy+11,cx,y+2),fill="#facc15",width=3)
        d.polygon([(cx-5,y+1),(cx+5,y+1),(cx,y+8)],fill="#facc15")
        d.ellipse((cx-12,cy-12,cx+12,cy+12),fill="#facc15",outline="#10131f",width=2)
        d.text((cx,cy),str(i),font=font(14,True),fill="#10131f",anchor="mm")
    return img
def wrap(d,text,f,max_width):
    # Short author-supplied paragraphs; split on spaces where available.
    lines=[]
    for para in text.split("\n"):
        current=""
        for word in para.split(" "):
            trial=(current+" "+word).strip()
            if current and d.textlength(trial,font=f)>max_width:lines.append(current);current=word
            else:current=trial
            if d.textlength(current,font=f)>max_width:
                part=""
                for ch in current:
                    if part and d.textlength(part+ch,font=f)>max_width:
                        lines.append(part);part=ch
                    else:part+=ch
                current=part
        lines.append(current)
    return lines
def page(lang,num,title,body,screenshot):
    canvas=Image.new("RGB",(1500,1190),"#f1f5f9");d=ImageDraw.Draw(canvas)
    d.rectangle((0,0,1500,108),fill="#10131f")
    d.text((48,24),f"FishingAuto V{VERSION}  |  {lang}",font=font(25,True),fill="#c4b5fd")
    d.text((48,63),f"{num:02d}  {title}",font=font(29,True),fill="white")
    picture=screenshot.copy();picture.thumbnail((1400,770),Image.Resampling.LANCZOS)
    x=(1500-picture.width)//2;y=134
    d.rounded_rectangle((x-5,y-5,x+picture.width+5,y+picture.height+5),radius=8,fill="#cbd5e1")
    canvas.paste(picture,(x,y))
    yy=max(530,y+picture.height+30)
    for i,line in enumerate(wrap(d,body,font(24),1380)):
        d.text((60,yy+i*35),line,font=font(24),fill="#172033")
    end=yy+len(wrap(d,body,font(24),1380))*35
    if end>1130:raise RuntimeError("Manual body exceeds page: "+title)
    d.line((50,1140,1450,1140),fill="#cbd5e1",width=2)
    footer=("ภาพ UI จริงจากการทดสอบ Windows / ยังไม่ยืนยันการเปิดใช้งานด้วย Key จริง" if lang=="TH" else "Actual Windows UI capture / live license activation not verified")
    d.text((50,1151),footer,font=font(18),fill="#475569")
    d.text((1450,1151),f"{num:02d}/14",font=font(18),fill="#475569",anchor="ra")
    return canvas
SECTIONS=[
("download","ดาวน์โหลดและแตก ZIP","Download and extract","ดาวน์โหลด ZIP ที่ตรงกับเวอร์ชันจาก GitHub Releases ตรวจ SHA-256 และแตกทั้งโฟลเดอร์ก่อนเปิด EXE ห้ามแยกไฟล์ _internal ออก","Download the versioned ZIP from GitHub Releases. Verify its SHA-256 and extract the entire folder. Keep _internal beside the executable."),
("startup","เปิด FishingAuto.exe","Open FishingAuto.exe","ดับเบิลคลิก FishingAuto.exe จากโฟลเดอร์ที่แตกไว้ ไม่ต้องติดตั้ง Python หน้าต่างขอ Key จะปรากฏหากยังไม่มีไฟล์ Key","Double-click FishingAuto.exe in the extracted folder. Python is not required. The license prompt appears if no key is stored."),
("startup","เริ่มใช้งานครั้งแรก","First launch","ใส่ Key ของตนเองในหน้าต่างจริงนี้ โปรแกรมจะตรวจสอบสิทธิ์และ HWID ผ่านเซิร์ฟเวอร์ ห้ามส่ง Key ให้ผู้อื่น","Enter your own license key in this actual prompt. Server validation and HWID checks are required. Do not share your key."),
("dashboard","หน้าต่างโปรแกรม","Application overview","1 เริ่มหรือหยุดด้วย F10  2 บันทึกการตั้งค่า  3 เลือกแท็บที่ต้องการ ตรวจสอบเวลา License ก่อนเริ่ม","1 Start or stop with F10.  2 Save settings.  3 Choose a tab. Check the remaining license time before starting."),
("dashboard","เมนูและปุ่มหลัก","Main menus and controls","ภาพรวมแสดงสถิติ ตั้งค่าใช้ปรับ Engine เติมเหยื่อใช้ทดสอบ Refill โอเวอร์เลย์ใช้ปรับการแสดงผล และบันทึกรวมข้อความตรวจสอบ","Dashboard shows metrics. Settings edits engine parameters. Refill tests bait transfer. Overlay controls visualization. Logs contains diagnostic messages."),
("settings","การตั้งค่า Engine","Engine settings","ปรับค่าเมื่อหยุด Engine เท่านั้น เลือกพารามิเตอร์เพื่ออ่านคำอธิบาย กดบันทึก หรือยกเลิกค่าที่แก้ไข","Stop the engine before editing. Select a parameter to inspect its description. Save or discard changes."),
("refill","การใช้งานระบบ Test","Test functions","Test L ทดสอบเปิดท้ายรถอย่างเดียว Test Refill ทดสอบหนึ่งรอบ ใช้เกม FHD 1920 × 1080 และปิด Inventory ก่อนเริ่ม","Test L opens the trunk only. Test Refill attempts one full sequence. Use a 1920 × 1080 game client and close inventory first."),
("refill","ตรวจสอบ Diagnostics","Diagnostics","Offline Detection Preview อ่านภาพในเครื่องเท่านั้น ไม่ควบคุมเกม เมื่อเกิด Error ตรวจไฟล์ล่าสุดใน refill_debug และดู Logs","Offline Detection Preview reads a local image without controlling the game. On failure, inspect the latest refill_debug image and Logs."),
("logs","ตรวจสอบ Log","Log viewer","ค้นหา กรองระดับหรือแหล่งที่มา คัดลอก หรือส่งออก Log ปิด Auto Scroll เพื่ออ่านย้อนหลัง Clear Log ไม่ลบไฟล์ประวัติ","Search or filter by level or source, copy or export logs. Disable Auto Scroll to read earlier entries. Clear Log retains disk history."),
("appearance","เปลี่ยนภาษา","Change language","กดปุ่ม TH หรือ EN ข้างเลขเวอร์ชันเพื่อสลับภาษา การเปลี่ยนมีผลทันทีและบันทึกอัตโนมัติ ข้อความทางเทคนิคอาจคงภาษาเดิม","Click TH or EN next to the version number to switch languages. The selection applies immediately and is saved. Technical text may retain its original language."),
("appearance","เปลี่ยนธีมและสี","Change theme and color","ในแท็บธีม เลือกธีม 6 แบบ หรือกดเลือกสีเพื่อกำหนด Accent Color ใช้คืนค่าเริ่มต้นเพื่อกลับไป Dark และล้างสีที่กำหนด","In the Theme tab, choose one of six themes or select a custom accent color. Reset to Default restores Dark and clears the custom accent."),
("appearance","การอัปเดตเวอร์ชัน","Update versions","ตรวจสอบอัปเดต หยุด Engine ก่อนติดตั้ง โปรแกรมตรวจ SHA-256 และติดตั้งแยกโฟลเดอร์ เวอร์ชันเดิมยังอยู่สำหรับย้อนกลับ","Check for updates. Stop the engine before installing. The updater verifies SHA-256 and stages a separate version. Keep the old version for rollback."),
("logs","การแก้ปัญหาเบื้องต้น","Troubleshooting","เมื่อพบ Error ให้หยุด Engine ตรวจข้อความและไฟล์ Log หากเปิด EXE ไม่ได้ ให้แตก ZIP ใหม่ทั้งชุดและตรวจ startup-error.log","On errors, stop the engine and inspect Logs. If the EXE does not start, extract the complete ZIP again and inspect startup-error.log."),
("dashboard","หยุดและปิดโปรแกรม","Stop and close","กด F10 เพื่อหยุด รอจนสถานะหยุดแล้วจึงปิดหน้าต่าง หลีกเลี่ยงการบังคับปิดระหว่างส่งคำสั่งหรืออัปเดต","Press F10 to stop. Wait for the stopped state before closing. Avoid forced termination during input or an update."),
]
def capture_ui(env,language):
    import tkinter as tk
    os.environ.update(env)
    from main import App
    from responsive_ui import reveal
    a=App()
    try:
        a.display_graph.set(False);a.display_statistics.set(False);a.apply_graph_display(persist=False)
        a.appearance.change(language=language,theme="Dark",accent="",persist=False)
        a.root.lift();a.root.attributes("-topmost",True);a.root.update()
        a.write("QA example: application started","System","INFO")
        a.write("QA example: asset verification complete","Diagnostics","SUCCESS")
        a.log_viewer.refresh(True)
        out={}
        def shot(name,page_widget,widgets,scroll=None):
            a.tabs.select(page_widget);a.root.update()
            if scroll is not None and widgets:reveal(scroll,widgets[0]);a.root.update()
            time.sleep(.2);a.root.update()
            x,y=a.root.winfo_rootx(),a.root.winfo_rooty();w,h=a.root.winfo_width(),a.root.winfo_height()
            img=grab((x,y,x+w,y+h))
            rects=[]
            for widget in widgets:
                if widget.winfo_ismapped():
                    rects.append((widget.winfo_rootx()-x,widget.winfo_rooty()-y,widget.winfo_rootx()-x+widget.winfo_width(),widget.winfo_rooty()-y+widget.winfo_height()))
            result=annotate(img,rects);result.save(IMAGES/f"{language}_{name}.png");out[name]=result
        shot("dashboard",a.dashboard_page,[a.start_button,a.global_save,a.tabs])
        shot("settings",a.tuning_page,[a.pro_settings.name_label,a.pro_settings.save_button],a.pro_settings.canvas)
        shot("appearance",a.theme_page,[a.language_button,a.appearance.panel])
        shot("refill",a.refill_page,[a.refill_panel.test_button,a.refill_panel.test_l_button,a.refill_panel.preview_button],a.refill_panel.surface.canvas)
        shot("overlay",a.overlay_page,[a.test_button,a.game_switch],a.overlay_scroll.canvas)
        shot("logs",a.tabs.tabs()[-1],[a.log_viewer.text])
        return out
    finally:
        a.root.destroy()
with tempfile.TemporaryDirectory(prefix="FA-manual-") as t:
    isolated=Path(t)
    env=dict(os.environ,LOCALAPPDATA=str(isolated),FISHINGAUTO_KEY_FILE=str(isolated/"empty-key.txt"))
    startup=startup_capture(env)
    for lang in ("TH","EN"):
        shots=capture_ui(env,lang);shots["startup"]=startup;shots["download"]=startup
        pages=[]
        for num,(key,th,en,bth,ben) in enumerate(SECTIONS,1):
            p=page(lang,num,th if lang=="TH" else en,bth if lang=="TH" else ben,shots[key])
            p.save(IMAGES/f"{lang}_Topic_{num:02d}.png")
            pages.append(p)
        pages[0].save(DOCS/f"UserGuide_{lang}.pdf",save_all=True,append_images=pages[1:],resolution=150)
        page(lang,4,"เริ่มใช้งานฉบับย่อ" if lang=="TH" else "Quick start",SECTIONS[3][3] if lang=="TH" else SECTIONS[3][4],shots["dashboard"]).save(DOCS/f"QuickStart_{lang}.png")
print("MANUAL_CAPTURE_OK: actual EXE prompt, actual source GUI screenshots, two 14-page PDF guides")
