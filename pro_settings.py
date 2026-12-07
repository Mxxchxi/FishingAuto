"""Fusion Pro: editable settings are a view of the existing validated config."""
import math
import tkinter as tk
from tkinter import font as tkfont
from responsive_ui import reveal
from tkinter import ttk, messagebox
from settings import DEFAULT, RANGES, validate
from bait_refill import REFILL_KEYS

BG="#10131f"; PANEL="#202438"; ROW="#191d2d"; FG="#e8e9f4"; MUTED="#a6acc6"; ACC="#a78bfa"
GROUPS=(
 ("GENERAL",("window","start_key","fps")),
 ("CONTROL",("deadband","prediction","control_strength","velocity_smoothing","velocity_limit")),
 ("THRESHOLDS",("fish_threshold","bar_threshold","mini_threshold")),
)
META={
 "window":("Window Title","ชื่อหน้าต่างที่โปรแกรมใช้ค้นหาเกม","",None,FG),
 "start_key":("Start Key","ปุ่มเริ่มตกปลา: A-Z, 0-9, SPACE หรือ LMB เว้นว่างเพื่อเริ่มเอง","",None,FG),
 "fps":("Target FPS","จำนวนเฟรมเป้าหมายสำหรับตรวจจับภาพต่อวินาที","FPS",1,FG),
 "deadband":("Deadband","ระยะคลาดเคลื่อนที่ยอมรับได้ก่อนเปลี่ยนสถานะการกดเมาส์","px",1,FG),
 "prediction":("Prediction","ระยะเวลาคาดการณ์ความคลาดเคลื่อนของตำแหน่งสัมพัทธ์ล่วงหน้า","s",.01,FG),
 "control_strength":("Control Strength","ตัวคูณความไวต่อระยะห่างระหว่างปลากับแถบควบคุม ไม่ใช่แรงกดเมาส์จริง","x",.05,FG),
 "velocity_smoothing":("Velocity Smoothing","ลดความผันผวนของค่าประมาณความเร็วสัมพัทธ์","",.01,FG),
 "velocity_limit":("Velocity Limit","จำกัดความเร็วสัมพัทธ์สูงสุดที่ใช้ในการคาดการณ์","px/s",10,FG),
 "fish_threshold":("Fish Threshold","เกณฑ์พื้นที่วัตถุสีขาวสำหรับตรวจจับปลา ค่า 0.75 ใช้พื้นที่ขั้นต่ำเดิม 65 px²","",.01,"#fda4af"),
 "bar_threshold":("Bar Threshold","เกณฑ์คะแนนภาพต้นแบบของขอบบนและขอบล่างแถบควบคุมรวมกัน","",.01,"#86efac"),
 "mini_threshold":("Tube Threshold","เกณฑ์ความคล้ายของภาพต้นแบบสำหรับตรวจจับมินิเกม","",.01,"#67e8f9"),
}
KEYS=tuple(k for _,ks in GROUPS for k in ks)

def parse_field(key,value):
    # Same conversion and limits as settings.validate, without editing the config.
    return validate({key:value})[key]

def inspect_values(values,saved):
    invalid={};changed=set()
    for key in KEYS:
        try:
            parsed=parse_field(key,values[key])
            if parsed!=saved.get(key,DEFAULT[key]):changed.add(key)
        except (ValueError,TypeError,OverflowError) as e:
            invalid[key]=str(e)
            changed.add(key)
    return invalid,changed

def slider_number(key,value):
    lo,hi=RANGES[key];step=META[key][3]
    n=lo+round((float(value)-lo)/step)*step
    return int(round(n)) if isinstance(DEFAULT[key],int) else round(max(lo,min(hi,n)),8)

def display_value(key,value):
    if key=="start_key" and value=="":return "Manual"
    return str(value)

class ProSettings(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent)
        self.app=app;self.invalid={};self.changed=set();self.selected="control_strength";self.locked=False;self.syncing=False
        self.entries={};self.rows={};self.labels={};self.bars={};self.group_buttons=[];self.traces=[]
        style=ttk.Style(self)
        style.configure("Pro.TEntry",fieldbackground="#30354a",foreground=FG,insertcolor=FG,bordercolor="#41465a",lightcolor="#41465a",darkcolor="#41465a",padding=3)
        style.configure("ProChanged.TEntry",fieldbackground="#343047",foreground=FG,insertcolor=FG,bordercolor=ACC,lightcolor=ACC,darkcolor=ACC,padding=3)
        style.configure("ProInvalid.TEntry",fieldbackground="#3c2635",foreground="#fda4af",insertcolor=FG,bordercolor="#f87171",lightcolor="#f87171",darkcolor="#f87171",padding=3)
        for name in ("Pro.TEntry","ProChanged.TEntry","ProInvalid.TEntry"):
            style.map(name,fieldbackground=[("disabled","#202438")],foreground=[("disabled","#8990a6")])
        style.configure("Pro.TButton",padding=(7,3),background="#30354a",foreground=FG,bordercolor="#41465a",lightcolor="#41465a",darkcolor="#41465a",font=("Segoe UI",9))
        style.configure("ProAccent.TButton",padding=(10,4),background="#6946bd",foreground="white",bordercolor="#6946bd",lightcolor="#6946bd",darkcolor="#6946bd",font=("Segoe UI",9,"bold"))
        style.map("ProAccent.TButton",background=[("disabled","#30354a"),("active","#7954ce")],foreground=[("disabled",MUTED)])
        style.configure("Pro.Horizontal.TScale",background=PANEL,troughcolor="#151a2b",bordercolor=PANEL,lightcolor="#6946bd",darkcolor="#6946bd")
        # Footer remains visible while the two-column settings surface scrolls.
        footer=ttk.Frame(self,style="Card.TFrame",padding=(8,6));footer.pack(side="bottom",fill="x",pady=(6,0));self.footer=footer
        self.summary=tk.StringVar();self.summary_label=ttk.Label(footer,textvariable=self.summary,style="Card.TLabel",font=("Segoe UI",9,"bold"));self.summary_label.pack(side="left")
        self.save_button=ttk.Button(footer,text="Save",style="ProAccent.TButton",command=app.save);self.save_button.pack(side="right")
        self.discard_button=ttk.Button(footer,text="Discard",style="Pro.TButton",command=self.discard);self.discard_button.pack(side="right",padx=4)
        self.reset_button=ttk.Button(footer,text="Reset All",style="Pro.TButton",command=lambda:self.reset(KEYS+REFILL_KEYS));self.reset_button.pack(side="right")
        header=ttk.Frame(self);header.pack(fill="x",pady=(0,5))
        ttk.Label(header,text="FUSION PRO",font=("Segoe UI",13,"bold"),foreground=ACC).pack(side="left")
        ttk.Button(header,text="Inspector",style="Pro.TButton",command=lambda:reveal(self.canvas,self.name_label)).pack(side="right",padx=2)
        ttk.Label(header,text="11 parameters  /  3 groups + Refill",foreground=MUTED,font=("Segoe UI",9)).pack(side="right")
        container=ttk.Frame(self);container.pack(fill="both",expand=True)
        self.canvas=tk.Canvas(container,bg=BG,highlightthickness=0)
        container.columnconfigure(0,weight=1);container.rowconfigure(0,weight=1)
        self.canvas.grid(row=0,column=0,sticky="nsew")
        self.scrollbar=ttk.Scrollbar(container,orient="vertical",command=self.canvas.yview)
        self.hscroll=ttk.Scrollbar(container,orient="horizontal",command=self.canvas.xview)
        self.scrollbar.grid(row=0,column=1,sticky="ns");self.hscroll.grid(row=1,column=0,sticky="ew")
        self.canvas.configure(yscrollcommand=self.scrollbar.set,xscrollcommand=self.hscroll.set)
        self.stacked=None
        self.body=ttk.Frame(self.canvas);self.wid=self.canvas.create_window(0,0,window=self.body,anchor="nw")
        self.body.columnconfigure(0,weight=5);self.body.columnconfigure(1,weight=3);self.body.rowconfigure(0,weight=1)
        self.body.bind("<Configure>",self.reflow)
        self.canvas.bind("<Configure>",self.reflow)
        self.left=ttk.Frame(self.body);self.left.grid(row=0,column=0,sticky="nsew",padx=(0,5))
        self.right=ttk.Frame(self.body,style="Card.TFrame",padding=10);self.right.grid(row=0,column=1,sticky="nsew",padx=(5,0))
        for title,keys in GROUPS:
            group=ttk.Frame(self.left,style="Card.TFrame",padding=(8,4));group.pack(fill="x",pady=(0,4))
            head=ttk.Frame(group,style="Card.TFrame");head.pack(fill="x")
            ttk.Label(head,text=title,style="Muted.TLabel",font=("Segoe UI",9,"bold")).pack(side="left")
            reset=ttk.Button(head,text="Reset",style="Pro.TButton",command=lambda ks=keys:self.reset(ks));reset.pack(side="right");self.group_buttons.append(reset)
            for key in keys:self.make_row(group,key)
        refill=ttk.Frame(self.left,style="Card.TFrame",padding=(8,5));refill.pack(fill="x",pady=(0,4))
        ttk.Label(refill,text="AUTO REFILL BAIT",style="Muted.TLabel",font=("Segoe UI",9,"bold")).pack(anchor="w")
        self.refill_switch=ttk.Checkbutton(refill,text="Auto Refill Bait",variable=app.vars["auto_refill_bait"],style="Toggle.TCheckbutton");self.refill_switch.pack(anchor="w",pady=3)
        self.refill_controls={}
        for key,label in (("refill_mode","Mode"),("refill_rounds","Every N Rounds"),("refill_minutes","Every N Minutes")):
            row=ttk.Frame(refill,style="Card.TFrame");row.pack(fill="x",pady=2)
            ttk.Label(row,text=label,style="Card.TLabel").pack(side="left")
            entry=ttk.Combobox(row,textvariable=app.vars[key],values=("round","time"),state="readonly",width=9) if key=="refill_mode" else ttk.Entry(row,textvariable=app.vars[key],width=9,style="Pro.TEntry")
            entry.pack(side="right");self.refill_controls[key]=entry
            entry.bind("<FocusIn>",lambda e:reveal(self.canvas,e.widget))
        ttk.Label(refill,text="เติมเหยื่อไส้เดือนหลังจบรอบตกปลา เมื่อถึงจำนวนรอบหรือเวลาที่กำหนด ต้องเปิดใช้ก่อน START",style="Muted.TLabel",wraplength=300,font=("Segoe UI",9)).pack(anchor="w",pady=3)
        ttk.Label(refill,text="L → Worm bait ×2 → MAX → CONFIRM → ESC",style="Muted.TLabel",wraplength=300).pack(anchor="w")
        self.build_inspector()
        # Local wheel bindings only: no global scroll interception in other pages.
        def bind_wheel(widget):
            if not isinstance(widget,(ttk.Entry,ttk.Scale)):
                widget.bind("<MouseWheel>",self.wheel,add="+")
            for child in widget.winfo_children():bind_wheel(child)
        bind_wheel(self.body);self.canvas.bind("<MouseWheel>",self.wheel)
        for key in KEYS+REFILL_KEYS:
            var=app.vars[key];ident=var.trace_add("write",lambda *_:self.refresh());self.traces.append((var,ident))
        self.bind("<Destroy>",self.cleanup,add="+")
        self.refresh()
    def cleanup(self,event):
        if event.widget is self:
            for var,ident in self.traces:
                try:var.trace_remove("write",ident)
                except tk.TclError:pass
    def wheel(self,event):
        if self.scrollbar.winfo_ismapped():
            self.canvas.yview_scroll(-int(event.delta/120),"units");return "break"
    def reflow(self,event=None):
        width=self.canvas.winfo_width()
        if width<2:return
        stacked=width<680
        if stacked!=self.stacked:
            self.stacked=stacked
            self.body.columnconfigure(0,weight=1 if stacked else 5)
            self.body.columnconfigure(1,weight=0 if stacked else 3)
            self.body.rowconfigure(0,weight=0 if stacked else 1)
            self.left.grid_configure(row=0,column=0,columnspan=2 if stacked else 1,padx=(0,0 if stacked else 5))
            self.right.grid_configure(row=1 if stacked else 0,column=0 if stacked else 1,columnspan=2 if stacked else 1,padx=(0 if stacked else 5,0),pady=(4,0) if stacked else 0)
        actual=max(width,self.body.winfo_reqwidth())
        self.canvas.itemconfigure(self.wid,width=actual)
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        needed=self.body.winfo_reqheight()>self.canvas.winfo_height()+2
        self.scrollbar.state(["!disabled"] if needed else ["disabled"])
        self.hscroll.state(["!disabled"] if actual>width else ["disabled"])
        if not needed:self.canvas.yview_moveto(0)
        if actual<=width:self.canvas.xview_moveto(0)
    def make_row(self,parent,key):
        name,desc,unit,step,color=META[key]
        row=tk.Frame(parent,bg=ROW);row.pack(fill="x",pady=1);self.rows[key]=row
        row.columnconfigure(0,weight=1);row.columnconfigure(1,weight=1)
        label=tk.Label(row,text=name,fg=color,bg=ROW,font=("Segoe UI",9),anchor="w",padx=5);label.grid(row=0,column=0,sticky="ew");self.labels[key]=label
        label.bind("<Button-1>",lambda e,k=key:self.select(k))
        if key in RANGES:
            bar=tk.Canvas(row,width=62,height=10,bg=ROW,highlightthickness=0);bar.grid(row=0,column=1,sticky="ew",padx=5);self.bars[key]=bar
            bar.bind("<Button-1>",lambda e,k=key:self.select(k));bar.bind("<Configure>",lambda e,k=key:self.draw_bar(k))
        entry=ttk.Entry(row,textvariable=self.app.vars[key],width=12 if key=="window" else 9,style="Pro.TEntry",font=("Segoe UI",9));entry.grid(row=0,column=2,sticky="e",padx=(3,5),pady=1);self.entries[key]=entry
        entry.bind("<FocusIn>",lambda e,k=key:(self.select(k),reveal(self.canvas,e.widget)))
        if key in RANGES:
            entry.bind("<Up>",lambda e,k=key:self.step_key(k,1))
            entry.bind("<Down>",lambda e,k=key:self.step_key(k,-1))
    def build_inspector(self):
        p=self.right
        ttk.Label(p,text="PRECISION CONTROL",style="Muted.TLabel",font=("Segoe UI",9,"bold")).pack(anchor="w")
        self.name=tk.StringVar();self.current=tk.StringVar();self.desc=tk.StringVar();self.range_text=tk.StringVar();self.default_text=tk.StringVar()
        self.name_label=ttk.Label(p,textvariable=self.name,style="Card.TLabel",font=("Segoe UI",11,"bold"));self.name_label.pack(anchor="w",pady=(7,0))
        self.value_label=ttk.Label(p,textvariable=self.current,style="Card.TLabel",font=("Segoe UI",21,"bold"));self.value_label.pack(anchor="w")
        self.adjust=ttk.Frame(p,style="Card.TFrame");self.adjust.pack(fill="x",pady=(2,4))
        self.scale_var=tk.DoubleVar(value=1)
        self.scale=ttk.Scale(self.adjust,variable=self.scale_var,style="Pro.Horizontal.TScale",command=self.on_slider);self.scale.pack(fill="x",pady=3)
        self.scale.bind("<Left>",lambda e:self.step_key(self.selected,-1));self.scale.bind("<Right>",lambda e:self.step_key(self.selected,1))
        self.scale.bind("<Up>",lambda e:self.step_key(self.selected,1));self.scale.bind("<Down>",lambda e:self.step_key(self.selected,-1))
        fine=ttk.Frame(self.adjust,style="Card.TFrame");fine.pack(fill="x")
        self.minus=ttk.Button(fine,text="−",width=3,style="Pro.TButton",command=lambda:self.step_key(self.selected,-1));self.minus.pack(side="left")
        self.plus=ttk.Button(fine,text="+",width=3,style="Pro.TButton",command=lambda:self.step_key(self.selected,1));self.plus.pack(side="right")
        ttk.Label(fine,text="Fine adjustment",style="Muted.TLabel",font=("Segoe UI",9)).pack()
        families={f.casefold():f for f in tkfont.families(self)}
        self.description_font=next((families[f] for f in ("leelawadee ui","tahoma","noto sans thai","segoe ui") if f in families),"TkDefaultFont")
        self.description=ttk.Label(p,textvariable=self.desc,style="Muted.TLabel",wraplength=240,font=(self.description_font,9));self.description.pack(fill="x",pady=(4,4))
        ttk.Label(p,textvariable=self.range_text,style="Muted.TLabel",font=("Segoe UI",9)).pack(anchor="w")
        ttk.Label(p,textvariable=self.default_text,style="Muted.TLabel",font=("Segoe UI",9)).pack(anchor="w",pady=(0,4))
        self.single_reset=ttk.Button(p,text="Reset Parameter",style="Pro.TButton",command=lambda:self.reset((self.selected,)));self.single_reset.pack(fill="x")
        ttk.Separator(p).pack(fill="x",pady=6)
        ttk.Label(p,text="DETECTION REFERENCE",style="Muted.TLabel",font=("Segoe UI",9,"bold")).pack(anchor="w")
        self.reference=tk.Canvas(p,bg=ROW,height=106,width=210,highlightthickness=0);self.reference.pack(fill="x",pady=(4,0))
        self.reference.bind("<Configure>",lambda e:self.draw_reference())
        ttk.Label(p,text="Schematic / not live detection",style="Muted.TLabel",font=("Segoe UI",8)).pack(anchor="w")
        p.bind("<Configure>",lambda e:self.description.configure(wraplength=max(120,min(360,e.width-24))))
    def select(self,key):
        self.selected=key;self.refresh()
    def reset(self,keys):
        if self.locked:return
        for key in keys:self.app.vars[key].set(DEFAULT[key] if isinstance(DEFAULT[key],bool) else str(DEFAULT[key]))
    def discard(self):
        if self.locked:return
        for key in KEYS+REFILL_KEYS:
            value=self.app.cfg.get(key,DEFAULT[key]);self.app.vars[key].set(value if isinstance(DEFAULT[key],bool) else str(value))
    def reveal_invalid(self):
        if self.invalid:
            self.app.tabs.select(self.app.tuning_page)
            key=next(iter(self.invalid))
            if key in self.refill_controls:self.refill_controls[key].focus_set()
            else:self.select(key);self.entries[key].focus_set()
    def on_slider(self,value):
        if self.syncing or self.locked or self.selected not in RANGES:return
        self.app.vars[self.selected].set(str(slider_number(self.selected,value)))
    def step_key(self,key,direction):
        if not self.locked and key in RANGES:
            try:value=parse_field(key,self.app.vars[key].get())
            except (ValueError,TypeError,OverflowError):value=DEFAULT[key]
            lo,hi=RANGES[key];step=META[key][3]
            self.app.vars[key].set(str(slider_number(key,max(lo,min(hi,value+direction*step)))))
        return "break"
    def draw_bar(self,key):
        bar=self.bars[key];bar.delete("all");w=max(2,bar.winfo_width());h=max(2,bar.winfo_height())
        lo,hi=RANGES[key]
        try:ratio=(parse_field(key,self.app.vars[key].get())-lo)/(hi-lo)
        except (ValueError,TypeError,OverflowError):ratio=0
        bar.create_rectangle(0,h/2-2,w,h/2+2,fill="#41465a",outline="")
        if ratio>0:bar.create_rectangle(0,h/2-2,w*ratio,h/2+2,fill=META[key][4] if key.endswith("threshold") else ACC,outline="")
    def draw_reference(self):
        c=self.reference;c.delete("all");w=c.winfo_width();h=c.winfo_height()
        if w<20 or h<20:return
        x=18;y=7;right=44;bottom=h-7
        c.create_rectangle(x,y,right,bottom,outline="#67e8f9",fill="#193b50",width=3 if self.selected=="mini_threshold" else 1)
        c.create_rectangle(x+4,h*.36,right-4,h*.73,outline="#86efac",fill="#26584d",width=3 if self.selected=="bar_threshold" else 1)
        c.create_oval(x+8,h*.46,x+18,h*.46+7,fill="#fda4af",outline="white" if self.selected=="fish_threshold" else "")
        for key,label,yy in (("mini_threshold","TUBE",.18),("fish_threshold","FISH",.49),("bar_threshold","BAR",.78)):
            color=META[key][4];v=self.app.vars[key].get()
            c.create_line(right,h*yy,58,h*yy,fill=color)
            c.create_text(64,h*yy,text=label,anchor="w",fill=color,font=("Segoe UI",8,"bold"))
            c.create_text(w-7,h*yy,text=v[:12],anchor="e",fill=FG,font=("Segoe UI",9))
    def set_locked(self,locked):
        if self.locked!=bool(locked):
            self.locked=bool(locked);self.refresh()
    def refresh(self):
        if self.syncing:return
        self.syncing=True
        try:
            self.invalid,self.changed=inspect_values({k:self.app.vars[k].get() for k in KEYS},self.app.cfg)
            for k in REFILL_KEYS:
                try:
                    raw=self.app.vars[k].get()
                    v=validate({k:raw})[k]
                    if v!=self.app.cfg.get(k,DEFAULT[k]):self.changed.add(k)
                except (ValueError,TypeError,OverflowError) as exc:self.invalid[k]=str(exc);self.changed.add(k)
            self.refill_switch.state(["disabled"] if self.locked else ["!disabled"])
            for k,w in self.refill_controls.items():
                w.state(["disabled"] if self.locked else ["!disabled"])
                if k!="refill_mode":w.configure(style="ProInvalid.TEntry" if k in self.invalid else "ProChanged.TEntry" if k in self.changed else "Pro.TEntry")
            for key,entry in self.entries.items():
                entry.configure(style="ProInvalid.TEntry" if key in self.invalid else "ProChanged.TEntry" if key in self.changed else "Pro.TEntry")
                entry.state(["disabled"] if self.locked else ["!disabled"])
                bg="#292c43" if key==self.selected else ROW
                self.rows[key].configure(bg=bg);self.labels[key].configure(bg=bg)
                if key in self.bars:self.bars[key].configure(bg=bg);self.draw_bar(key)
            key=self.selected;name,desc,unit,step,color=META[key];raw=self.app.vars[key].get()
            self.name.set(name);self.name_label.configure(foreground=color)
            self.current.set((display_value(key,raw)[:24])+(" "+unit if unit else ""))
            self.value_label.configure(foreground="#fda4af" if key in self.invalid else FG)
            self.desc.set(self.invalid.get(key,desc))
            self.default_text.set("Default: "+display_value(key,DEFAULT[key]))
            self.range_text.set("Range: "+(" – ".join(map(str,RANGES[key])) if key in RANGES else "Text"))
            numeric=key in RANGES
            if numeric:
                lo,hi=RANGES[key];self.scale.configure(from_=lo,to=hi)
                try:v=parse_field(key,raw)
                except (ValueError,TypeError,OverflowError):v=DEFAULT[key]
                self.scale_var.set(v)
            for widget in (self.scale,self.minus,self.plus):widget.state(["disabled"] if self.locked or not numeric else ["!disabled"])
            for widget in self.group_buttons+[self.single_reset,self.reset_button]:widget.state(["disabled"] if self.locked else ["!disabled"])
            self.discard_button.state(["disabled"] if self.locked or not self.changed else ["!disabled"])
            self.save_button.state(["disabled"] if self.locked or self.invalid or not self.changed else ["!disabled"])
            self.summary.set("Locked / stop engine" if self.locked else f"{len(self.invalid)} invalid" if self.invalid else f"{len(self.changed)} unsaved" if self.changed else "All settings saved")
            self.summary_label.configure(foreground=MUTED if self.locked else "#fda4af" if self.invalid else "#facc15" if self.changed else "#86efac")
            self.draw_reference()
            alive=bool(self.app.worker and self.app.worker.is_alive())
            if not alive and not getattr(self.app,"starting",False):self.app.start_button.state(["disabled"] if self.invalid else ["!disabled"])
            self.app.global_save.state(["disabled"] if self.locked or self.invalid else ["!disabled"])
        finally:self.syncing=False
