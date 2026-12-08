"""Central language/theme preferences. Technical state and input values stay unchanged."""
import json,re,sys,weakref,os
from pathlib import Path
import tkinter as tk
from tkinter import ttk,colorchooser,messagebox
from app_storage import data_dir,atomic_json
from release_version import VERSION

# Semantic palette: bg, panel, row, entry, foreground, muted, border, accent.
THEMES={
 "Dark":("#10131f","#202438","#191d2d","#30354a","#e8e9f4","#a6acc6","#41465a","#a78bfa"),
 "Light":("#f3f5f9","#ffffff","#e9edf4","#f0f2f7","#172033","#475569","#aab5c5","#6440ae"),
 "Ocean Blue":("#0b1826","#142c41","#112339","#203d56","#e4f3ff","#a5c8df","#365875","#60a5fa"),
 "Emerald Green":("#0b211c","#14352d","#102b24","#20483a","#e1f7eb","#a4d3bc","#396553","#4ade80"),
 "Royal Purple":("#1a1227","#302143","#241a35","#402e56","#f1e7ff","#c5b3df","#5b4774","#c084fc"),
 "Crimson Red":("#26131b","#40232d","#321b24","#57313e","#ffe8ee","#deb3c0","#754658","#fb7185"),
}
NEW_THEMES={
    "Midnight Marina": ("#0a1421","#13263a","#101e30","#1c344b","#eaf5fc","#a6c5d7","#36566e","#57d9ef"),
    "Copper Dock": ("#181615","#282321","#211d1b","#362d28","#f8eee6","#cfb7a8","#654c3d","#f0a56a"),
    "Violet Current": ("#151125","#241b3b","#1d1631","#362951","#f4edff","#c8b6e5","#584573","#b995ff"),
    "Porcelain Harbor": ("#eef3f6","#ffffff","#e4ecef","#e8eff2","#172a36","#415966","#9cb1bd","#0b6e72"),
    "Carbon Pulse": ("#101211","#1c201d","#151916","#282e28","#f1f4ee","#b6c4b1","#475346","#c8f35b"),
}
THEMES.update(NEW_THEMES)
GRAPH_TRACES={
    "Midnight Marina": ("#57d9ef","#f5cc76"),
    "Copper Dock": ("#f0a56a","#a0c9e1"),
    "Violet Current": ("#b995ff","#85ebba"),
    "Porcelain Harbor": ("#6cdef0","#f5d17d"),
    "Carbon Pulse": ("#83d5ff","#c8f35b"),
}
BASE=THEMES["Dark"]
TH={
"Capture Personal Template":"แคปภาพต้นแบบส่วนตัว",
"Dashboard":"ภาพรวม","Settings":"ตั้งค่า","Refill":"เติมเหยื่อ","Overlay":"โอเวอร์เลย์","Logs":"บันทึก",
"Language & Appearance":"ภาษาและรูปลักษณ์","Language":"ภาษา","Theme":"ธีม","Accent Color":"สีเน้น","Choose Color":"เลือกสี","Reset to Default":"คืนค่าเริ่มต้น","Help / User Guide":"คู่มือใช้งาน","About":"เกี่ยวกับ",
"Check for Updates":"ตรวจสอบอัปเดต","Install Update":"ติดตั้งอัปเดต","Installed Versions":"เวอร์ชันที่ติดตั้ง","Update":"อัปเดต","Checking for updates...":"กำลังตรวจสอบอัปเดต...","No newer release found":"ไม่พบเวอร์ชันใหม่","Update available: ":"พบเวอร์ชันใหม่: ","Stop engine before updating.":"หยุดระบบก่อนอัปเดต","Download and verify new version?":"ดาวน์โหลดและตรวจสอบเวอร์ชันใหม่หรือไม่","Downloading update...":"กำลังดาวน์โหลดอัปเดต...","Update installed side by side":"ติดตั้งเวอร์ชันใหม่แยกโฟลเดอร์แล้ว","Open the new version after closing this program?":"เปิดเวอร์ชันใหม่หลังปิดโปรแกรมนี้หรือไม่","Illustrated guide is not included in this development candidate.":"Candidate นี้ยังไม่มีคู่มือภาพ","START / F10":"เริ่ม / F10","STOP / F10":"หยุด / F10","Save settings":"บันทึกค่า","Save":"บันทึก","Sync":"ซิงก์","RUNTIME":"เวลาทำงาน","LICENSE REMAINING":"เวลาใช้งานคงเหลือ",
"STOPPED":"หยุดแล้ว","STARTING":"กำลังเริ่ม","RUNNING":"ทำงาน","WAITING":"กำลังรอ","ERROR":"ผิดพลาด","READY":"พร้อม","DISABLED":"ปิดใช้งาน","TESTING":"กำลังทดสอบ","REFILLING":"กำลังเติมเหยื่อ","FOCUSING GAME":"กำลังสลับเข้าเกม","WAIT":"รอ","PASS":"ผ่าน","FAIL":"ไม่ผ่าน","ACTIVE":"กำลังทำงาน","SKIP":"ข้าม","CANCELLED":"ยกเลิก",
"Engine stopped - ready to start":"หยุดแล้ว พร้อมเริ่ม","Initializing engine":"กำลังเริ่มระบบ","Engine active - waiting for game":"กำลังรอเกม","Engine active - game focused":"เกมอยู่เบื้องหน้า","Stopping engine":"กำลังหยุด",
"Not connected":"ยังไม่เชื่อมต่อ","License check pending":"รอตรวจสอบสิทธิ์","Not tested":"ยังไม่ทดสอบ","Running...":"กำลังทำงาน...",
"Caught":"จับได้","Lost":"พลาด","Unknown":"ไม่ทราบผล","Win rate":"อัตราสำเร็จ","Runtime":"เวลาทำงาน","AVG TIME":"เวลาเฉลี่ย","FISH / HOUR":"ปลาต่อชั่วโมง","OVERLAY PREVIEW":"ตัวอย่างโอเวอร์เลย์","QUICK CONTROLS":"ควบคุมด่วน",
"Auto Fishing":"ตกปลาอัตโนมัติ","Auto Minigame":"มินิเกมอัตโนมัติ","Show Overlay":"แสดงโอเวอร์เลย์","Display Graph":"แสดงกราฟ","Display Statistics":"แสดงสถิติ","Settings apply on next start. Overlay switches apply live.":"ค่าตกปลามีผลเมื่อเริ่มใหม่ สวิตช์โอเวอร์เลย์มีผลทันที",
"FUSION PRO":"ตั้งค่าขั้นสูง","12 parameters  /  3 groups":"12 ค่า / 3 หมวด","GENERAL":"ทั่วไป","CONTROL":"ควบคุม","THRESHOLDS":"เกณฑ์ตรวจจับ","Window Title":"ชื่อหน้าต่าง","Start Key":"ปุ่มเริ่ม","Target FPS":"FPS เป้าหมาย","Deadband":"ช่วงคลาดเคลื่อน","Prediction":"การคาดการณ์","Control Strength":"ความไวควบคุม","Distance Response":"แรงตอบสนองตามระยะปลา","Velocity Smoothing":"ปรับความเร็วให้นิ่ง","Velocity Limit":"จำกัดความเร็ว","Fish Threshold":"เกณฑ์ปลา","Bar Threshold":"เกณฑ์แถบ","Tube Threshold":"เกณฑ์หลอด",
"Inspector":"รายละเอียด","Reset":"คืนค่า","Reset All":"คืนค่าทั้งหมด","Discard":"ยกเลิกการแก้ไข","PRECISION CONTROL":"ปรับละเอียด","Fine adjustment":"ปรับทีละขั้น","Reset Parameter":"คืนค่าพารามิเตอร์","DETECTION REFERENCE":"ภาพอ้างอิงตรวจจับ","Schematic / not live detection":"ภาพอธิบาย ไม่ใช่ผลตรวจจับจริง","All settings saved":"บันทึกค่าทั้งหมดแล้ว","Locked / stop engine":"ล็อกอยู่ / หยุดระบบก่อน","Manual":"เริ่มเอง",
"REFILL CONTROL CENTER":"ศูนย์ควบคุมเติมเหยื่อ","FHD STANDARD | Game client 1920 × 1080 only":"มาตรฐาน FHD | เกม 1920 × 1080 เท่านั้น","STATUS":"สถานะ","TOTAL REFILLS":"จำนวนครั้งที่เติม","NEXT REFILL":"เติมครั้งถัดไป","REFILL SETTINGS":"ตั้งค่าเติมเหยื่อ","Auto Refill Bait":"เติมเหยื่ออัตโนมัติ","Mode":"โหมด","Every N Rounds":"ทุก N รอบ","Every N Minutes":"ทุก N นาที","L Input Method":"วิธีกด L","L Hold (10–1000 ms)":"เวลากด L (ms)","Focus Delay (ms)":"รอสลับเกม (ms)","Inventory: L  /  Worm  /  MAX":"กระเป๋า: L / ไส้เดือน / สูงสุด",
"Reset Refill":"คืนค่าเติมเหยื่อ","REFILL SEQUENCE":"ขั้นตอนเติมเหยื่อ","Open inventory (L)":"เปิดกระเป๋า (L)","Verify trunk open":"ตรวจสอบท้ายรถ","Detect worm bait / double click":"ตรวจหาเหยื่อ / ดับเบิลคลิก","Verify Take Item / click MAX":"ตรวจ Take Item / กด MAX","Verify MAX / click CONFIRM":"ตรวจ MAX / กด CONFIRM","Verify confirm / close inventory":"ตรวจยืนยัน / ปิดกระเป๋า","Inventory closed":"ปิดกระเป๋าแล้ว","Test Refill":"ทดสอบเติมเหยื่อ","Test L":"ทดสอบ L","Offline Detection Preview":"ตรวจจับจากภาพ","Stop Test / F10":"หยุดทดสอบ / F10","Diagnostics are in Logs; last error image is saved locally.":"ดูรายละเอียดในบันทึก ภาพข้อผิดพลาดล่าสุดเก็บในเครื่อง",
"GAME OVERLAY":"โอเวอร์เลย์เกม","Enable Game Overlay":"เปิดโอเวอร์เลย์เกม","Tube":"หลอด","Control Bar":"แถบควบคุม","Fish Marker":"ตำแหน่งปลา","Status Text":"ข้อความสถานะ","Test Overlay":"ทดสอบโอเวอร์เลย์","Stop Test":"หยุดทดสอบ","GRAPH & STATISTICS":"กราฟและสถิติ","OVERLAY POSITION":"ตำแหน่งโอเวอร์เลย์","Top Left":"ซ้ายบน","Top Right":"ขวาบน","Bottom Left":"ซ้ายล่าง","Bottom Right":"ขวาล่าง","OPACITY (20–100%)":"ความทึบ (20–100%)",
"Search Log":"ค้นหาบันทึก","Level":"ระดับ","Source":"แหล่งที่มา","Auto Scroll":"เลื่อนอัตโนมัติ","Copy Selected":"คัดลอกที่เลือก","Copy All":"คัดลอกทั้งหมด","Export Log":"ส่งออกบันทึก","Clear Log":"ล้างบันทึก","Close":"ปิด","Clear the visible session? Disk history is retained.":"ล้างรายการบนหน้าจอหรือไม่ ประวัติในไฟล์ยังคงอยู่",
"Settings saved (applies on next start)":"บันทึกค่าแล้ว (มีผลเมื่อเริ่มใหม่)","Trunk open verified":"ตรวจสอบท้ายรถแล้ว","Worm bait located":"พบเหยื่อไส้เดือน","Take Item verified":"ตรวจสอบ Take Item แล้ว","MAX verified":"ตรวจสอบ MAX แล้ว","Refill sequence completed":"เติมเหยื่อครบขั้นตอน","Started: focus the game":"เริ่มแล้ว โปรดสลับเข้าเกม","Stopped; release attempted":"หยุดแล้ว พยายามปล่อยปุ่มแล้ว",
}
EN={
"เติมเหยื่อหลังจบรอบตกปลา ตั้งค่าแล้วกด Save ก่อนเริ่ม":"Refill after a completed round. Save settings before starting.",
"Test L: กด L ครั้งเดียว ตรวจสถานะท้ายรถต่อเนื่อง แล้วหยุด ไม่เติมเหยื่อ":"Test L opens the trunk once and stops without transferring bait.",
"ทดสอบจริง 1 ครั้ง: โปรแกรมสลับเข้าเกมเอง ให้ปิด Inventory ก่อนทดสอบ":"Runs one test. Close inventory first; the app activates the game.",
"ชื่อหน้าต่างที่โปรแกรมใช้ค้นหาเกม":"Window title used to locate the game.",
"ปุ่มเริ่มตกปลา: A-Z, 0-9, SPACE หรือ LMB เว้นว่างเพื่อเริ่มเอง":"Start key: A–Z, 0–9, SPACE or LMB. Leave blank for manual cast.",
"จำนวนเฟรมเป้าหมายสำหรับตรวจจับภาพต่อวินาที":"Target number of detection frames per second.",
"ระยะคลาดเคลื่อนที่ยอมรับได้ก่อนเปลี่ยนสถานะการกดเมาส์":"Acceptable error before changing mouse hold state.",
"ระยะเวลาคาดการณ์ความคลาดเคลื่อนของตำแหน่งสัมพัทธ์ล่วงหน้า":"Relative position prediction time.",
"ปรับความต่างของการตอบสนองเมื่อปลาอยู่ใกล้หรือไกล 0 ปิดการปรับตามระยะ 1 ค่ามาตรฐาน":"Adjust how much response changes with fish distance. 0 disables distance scaling. 1 is the default.",
"ตัวคูณความไวต่อระยะห่างระหว่างปลากับแถบควบคุม ไม่ใช่แรงกดเมาส์จริง":"Gain applied to relative position error, not physical pressure.",
"ลดความผันผวนของค่าประมาณความเร็วสัมพัทธ์":"Smooth relative velocity estimates.",
"จำกัดความเร็วสัมพัทธ์สูงสุดที่ใช้ในการคาดการณ์":"Limit relative velocity used for prediction.",
"เกณฑ์พื้นที่วัตถุสีขาวสำหรับตรวจจับปลา ค่า 0.75 ใช้พื้นที่ขั้นต่ำเดิม 65 px²":"White object area threshold. 0.75 uses original 65 px² minimum.",
"เกณฑ์คะแนนภาพต้นแบบของขอบบนและขอบล่างแถบควบคุมรวมกัน":"Combined top and bottom bar template score.",
"เกณฑ์ความคล้ายของภาพต้นแบบสำหรับตรวจจับมินิเกม":"Minigame template similarity threshold.",
}
def translate(text,language):
    text=str(text)
    if language=="EN":return EN.get(text,text)
    if text in TH:return TH[text]
    for prefix,new in (("Default: ","ค่าเริ่มต้น: "),("Range: ","ช่วง: "),("ERROR: ","ผิดพลาด: "),("Overlay: ","โอเวอร์เลย์: ")):
        if text.startswith(prefix):return new+text[len(prefix):]
    m=re.fullmatch(r"(\d+) (invalid|unsaved|Rounds|Min)",text)
    if m:return m[1]+" "+{"invalid":"ค่าไม่ถูกต้อง","unsaved":"ค่าที่ยังไม่บันทึก","Rounds":"รอบ","Min":"นาที"}[m[2]]
    return text # technical codes and unknown strings are intentionally retained

def luminance(hexcolor):
    a=[int(hexcolor[i:i+2],16)/255 for i in (1,3,5)]
    a=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in a]
    return sum(v*w for v,w in zip(a,(.2126,.7152,.0722)))
def contrast(a,b):
    x,y=sorted((luminance(a),luminance(b)));return (y+.05)/(x+.05)
def readable(background):
    return max(("#ffffff","#000000"),key=lambda x:contrast(x,background))
def valid_color(c):
    return isinstance(c,str) and re.fullmatch(r"#[0-9a-fA-F]{6}",c) is not None
def palette(theme,accent=""):
    bg,panel,row,entry,fg,muted,border,default=THEMES[theme]
    accent=accent if valid_color(accent) else default
    accent_text=accent if contrast(accent,panel)>=4.5 else fg
    mapping=dict(zip(BASE,(bg,panel,row,entry,fg,muted,border,accent_text)))
    for c in ("#151a2b","#111827","#252a3c","#292c43","#343047","#333851","#282b43"):mapping[c]=row if c in ("#151a2b","#111827") else entry
    for c in ("#6946bd","#7954ce","#514078","#51456f"):mapping[c]=accent
    mapping["#c4b5fd"]=accent_text
    for c in ("#72788e","#8990a6","#62687c","#94a3b8","#cbd5e1"):mapping[c]=muted
    if theme in ("Light","Porcelain Harbor"):
        mapping.update({"#4ade80":"#166534","#86efac":"#166534","#facc15":"#854d0e","#f87171":"#b91c1c","#fb7185":"#be123c","#fda4af":"#9f1239","#67e8f9":"#155e75","#3c2635":"#ffe4e6"})
    return mapping
STYLE_NAMES=(".","TFrame","Card.TFrame","Card.TLabel","Muted.TLabel","Metric.TLabel","TButton","Accent.TButton","Stop.TButton","TEntry","TCombobox","TCheckbutton","TNotebook","TNotebook.Tab","Overlay.TCheckbutton","Overlay.Horizontal.TScale","Toggle.TCheckbutton","Pro.TEntry","ProChanged.TEntry","ProInvalid.TEntry","Pro.TButton","ProAccent.TButton","Pro.Horizontal.TScale","TScrollbar","TLabel")
class AppearanceManager:
    def __init__(self,app,parent):
        self.app=app;self.root=app.root;self.path=data_dir()/"appearance.json"
        self.language="TH" if getattr(sys,"frozen",False) else "EN";self.theme="Dark";self.accent=""
        self.active=getattr(sys,"frozen",False)
        try:
            p=json.loads(self.path.read_text(encoding="utf-8"))
            if p.get("language") in ("TH","EN"):self.language=p["language"];self.active=True
            if p.get("theme") in THEMES:self.theme=p["theme"]
            if valid_color(p.get("accent")):self.accent=p["accent"]
        except (OSError,ValueError,AttributeError):pass
        self.styles=ttk.Style(self.root)
        self.base_styles={n:(self.styles.configure(n) or {},self.styles.map(n) or {}) for n in STYLE_NAMES}
        self.original_text=weakref.WeakKeyDictionary();self.original_colors=weakref.WeakKeyDictionary();self.mirrors=[]
        self.tab_names=[(x,app.tabs.tab(x,"text")) for x in app.tabs.tabs()]
        box=ttk.Frame(parent,style="Card.TFrame",padding=5);box.pack(fill="x",pady=(0,4))
        self.panel=box
        self.theme_var=tk.StringVar(value=self.theme)
        ttk.Label(box,text="Theme",style="Card.TLabel").grid(row=1,column=0,sticky="w")
        t=ttk.Combobox(box,textvariable=self.theme_var,values=tuple(THEMES),state="readonly",width=18);t.grid(row=1,column=1,columnspan=3,sticky="ew",padx=3);t.bind("<<ComboboxSelected>>",lambda e:self.change(theme=self.theme_var.get()))
        self.swatch=tk.Label(box,text="Accent Color",padx=4);self.swatch.grid(row=2,column=0,sticky="ew",pady=2)
        ttk.Button(box,text="Choose Color",command=self.pick).grid(row=2,column=1,sticky="ew")
        ttk.Button(box,text="Reset to Default",command=self.reset).grid(row=2,column=2,columnspan=2,sticky="ew")
        box.columnconfigure(1,weight=1);box.columnconfigure(3,weight=1)
        ttk.Button(box,text="Check for Updates",command=app.updater.check).grid(row=3,column=0,columnspan=2,sticky="ew",padx=2)
        ttk.Button(box,text="Install Update",command=app.updater.offer).grid(row=3,column=2,columnspan=2,sticky="ew",padx=2)
        ttk.Button(box,text="Installed Versions",command=app.updater.open_versions).grid(row=4,column=0,columnspan=2,sticky="ew",padx=2)
        ttk.Button(box,text="Help / User Guide",command=self.help).grid(row=4,column=2,sticky="ew",padx=2)
        ttk.Button(box,text="About",command=self.about).grid(row=4,column=3,sticky="ew",padx=2)
        ttk.Label(box,textvariable=app.updater.info,style="Muted.TLabel",wraplength=400).grid(row=5,column=0,columnspan=4,sticky="w")
        previews=ttk.Frame(parent)
        previews.pack(fill="x",pady=4)
        for i,(name,colors) in enumerate(NEW_THEMES.items()):
            column=i%3
            previews.columnconfigure(column,weight=1,uniform="theme-preview")
            card=ttk.Frame(previews,style="Card.TFrame",padding=5)
            card.grid(row=i//3,column=column,padx=3,pady=3,sticky="nsew")
            bg,panel,row,entry,fg,_,border,accent=colors
            preview=tk.Canvas(card,width=112,height=53,highlightthickness=0)
            preview.pack()
            preview.create_rectangle(0,0,112,53,fill=bg,outline="")
            preview.create_rectangle(5,5,107,15,fill=entry,outline="")
            preview.create_rectangle(5,5,39,15,fill=accent,outline="")
            preview.create_rectangle(5,21,48,48,fill=panel,outline=border)
            preview.create_text(27,34,text="Start",fill=fg,font=("Segoe UI",8))
            preview.create_rectangle(53,21,107,48,fill=THEMES["Midnight Marina"][0] if name=="Porcelain Harbor" else row,outline=border)
            fish,bar=GRAPH_TRACES[name]
            preview.create_line(58,39,69,29,80,35,90,26,102,30,fill=fish,width=2)
            preview.create_line(58,43,69,42,80,39,90,41,102,34,fill=bar,width=2)
            ttk.Button(card,text=name,command=lambda theme=name:self.change(theme=theme)).pack(fill="x",pady=(3,0))
        self.capture()
        # Mirror display variables instead of changing the engine's technical state.
        p=app.pro_settings;r=app.refill_panel
        vars=[app.engine_state,app.engine_detail,app.license_value,app.license_expiry,p.name,p.desc,p.current,p.range_text,p.default_text,p.summary,r.status,r.next_text,r.test_text,*r.sequence,app.preview_mode,app.updater.info]
        refs={str(v):v for v in vars}
        for w in self.walk(self.root):
            try:
                if w.winfo_class() not in ("TLabel","Label"):continue
                v=refs.get(str(w.cget("textvariable")))
                if v is None:continue
                display=tk.StringVar(master=self.root,value=v.get());w.configure(textvariable=display)
                def sync(*_,raw=v,out=display):
                    value=self.tr(raw.get())
                    if out.get()!=value:out.set(value)
                v.trace_add("write",sync);self.mirrors.append((v,display,sync))
            except tk.TclError:pass
        self.apply()
    def walk(self,w):
        yield w
        for c in w.winfo_children():
            if isinstance(c,tk.Toplevel):continue
            yield from self.walk(c)
    def capture(self):
        for w in self.walk(self.root):
            try:
                if "text" in w.keys() and not ("textvariable" in w.keys() and w.cget("textvariable")):
                    if w not in self.original_text:self.original_text[w]=str(w.cget("text"))
                if w not in self.original_colors:
                    self.original_colors[w]={k:str(w.cget(k)) for k in ("background","foreground","insertbackground","selectbackground","selectforeground","activebackground","activeforeground","selectcolor","highlightbackground","highlightcolor") if k in w.keys()}
            except tk.TclError:pass
    def tr(self,s):return translate(s,self.language) if self.active else str(s)
    def mapping(self):return palette(self.theme,self.accent)
    def color(self,c):return self.mapping().get(str(c).lower(),c)
    def apply(self):
        self.capture();m=palette(self.theme,self.accent)
        def color(v):return m.get(str(v).lower(),v)
        for name,(options,maps) in self.base_styles.items():
            if options:self.styles.configure(name,**{k:color(v) for k,v in options.items()})
            if maps:self.styles.map(name,**{k:[(*x[:-1],color(x[-1])) for x in values] for k,values in maps.items()})
        self.graph_colors=None
        if self.theme in GRAPH_TRACES:
            graph_theme="Midnight Marina" if self.theme=="Porcelain Harbor" else self.theme
            bg,_,_,_,fg,muted,border,_=THEMES[graph_theme]
            self.graph_colors=(bg,fg,muted,border,*GRAPH_TRACES[self.theme])
        bg=THEMES[self.theme][0];fg=THEMES[self.theme][4];accent=self.accent or THEMES[self.theme][7]
        self.styles.configure("TScrollbar",background=THEMES[self.theme][3],troughcolor=bg)
        for n in ("Accent.TButton","ProAccent.TButton"):
            self.styles.configure(n,background=accent,foreground=readable(accent))
            self.styles.map(n,background=[("disabled",THEMES[self.theme][3]),("active",accent)],foreground=[("disabled",THEMES[self.theme][5]),("!disabled",readable(accent))])
        self.styles.map("TNotebook.Tab",background=[("selected",accent)],foreground=[("selected",readable(accent)),("!selected",fg)])
        self.root.configure(bg=bg)
        for w,opts in list(self.original_colors.items()):
            try:
                if opts:w.configure(**{k:color(v) for k,v in opts.items()})
            except tk.TclError:pass
        for w,s in list(self.original_text.items()):
            try:w.configure(text=self.tr(s))
            except tk.TclError:pass
        for x,s in self.tab_names:self.app.tabs.tab(x,text=self.tr(s))
        for _,_,sync in self.mirrors:sync()
        self.app.language_button.configure(text="EN" if self.language=="TH" else "TH")
        self.swatch.configure(bg=accent,fg=readable(accent))
        from modern_ui import install_toggle_style
        install_toggle_style(self.root,self.styles,existing=self.app.toggle_images,palette=m)
        from log_viewer import COLORS
        for k,v in COLORS.items():self.app.log.tag_configure(k,foreground=color(v))
        self.app.pro_settings.refresh()
        self.app.log_viewer.translate=self.tr
        self.app.log_viewer.refresh(True)
    def toggle_language(self):
        self.change(language="EN" if self.language=="TH" else "TH")
    def change(self,language=None,theme=None,accent=None,persist=True):
        if language is not None:
            if language not in ("TH","EN"):raise ValueError("Invalid language")
            self.language=language;self.active=True
        if theme is not None:
            if theme not in THEMES:raise ValueError("Invalid theme")
            self.theme=theme
        if accent is not None:
            if accent!="" and not valid_color(accent):raise ValueError("Invalid accent")
            self.accent=accent
        self.theme_var.set(self.theme);self.apply()
        if persist:
            try:atomic_json(self.path,{"language":self.language,"theme":self.theme,"accent":self.accent})
            except OSError as e:messagebox.showerror(self.tr("Save settings"),str(e),parent=self.root)
    def about(self):
        messagebox.showinfo(self.tr("About"),f"FishingAuto V{VERSION}\nWindows x64 • Licensed\nFHD Refill standard",parent=self.root)
    def help(self):
        directory=Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parent
        guide=directory/"docs"/("UserGuide_"+self.language+".pdf")
        if guide.is_file():os.startfile(guide)
        else:messagebox.showinfo(self.tr("Help / User Guide"),self.tr("Illustrated guide is not included in this development candidate."),parent=self.root)
    def pick(self):
        _,value=colorchooser.askcolor(color=self.accent or THEMES[self.theme][7],parent=self.root,title=self.tr("Choose Color"))
        if value:self.change(accent=value)
    def reset(self):
        self.change(language="TH",theme="Dark",accent="")
