"""Refill tab, main-thread presentation only. Reuses the existing validated config."""
import tkinter as tk
from tkinter import ttk
from responsive_ui import ScrollSurface, grid_flow, columns_for
from bait_refill import REFILL_KEYS
from settings import DEFAULT, REFILL_METHODS
from refill_preview import open_preview

STEPS=("Open inventory (L)","Verify trunk open","Detect worm bait / double click","Verify Take Item / click MAX","Verify MAX / click CONFIRM","Verify confirm / close inventory","Inventory closed")
PHASES={"Open inventory (L)":0,"Trunk open verified":1,"Worm bait located":2,"Take Item verified":3,"MAX verified":4,"Confirm accepted by UI; transferred quantity not verified":5,"Refill sequence completed":6}
class RefillPanel(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent);self.app=app
        self.total=0;self.tests=0;self.auto=0;self.last_result="—";self.running=False
        self.status=tk.StringVar(value="DISABLED");self.total_text=tk.StringVar(value="0");self.next_text=tk.StringVar(value="—");self.test_text=tk.StringVar(value="Not tested")
        self.sequence=[tk.StringVar(value="WAIT") for _ in STEPS]
        self.surface=ScrollSurface(self);self.surface.pack(fill="both",expand=True)
        body=self.surface.body
        ttk.Label(body,text="REFILL CONTROL CENTER",foreground="#a78bfa",font=("Segoe UI",13,"bold")).pack(anchor="w",pady=(0,5))
        ttk.Label(body,text="FHD STANDARD | Game client 1920 × 1080 only",style="Muted.TLabel",wraplength=270).pack(anchor="w",pady=(0,4))
        stats=ttk.Frame(body);stats.pack(fill="x");self.cards=[]
        for name,var in (("STATUS",self.status),("TOTAL REFILLS",self.total_text),("NEXT REFILL",self.next_text)):
            card=ttk.Frame(stats,style="Card.TFrame",padding=7);self.cards.append(card)
            ttk.Label(card,text=name,style="Muted.TLabel",font=("Segoe UI",8,"bold")).pack(anchor="w")
            ttk.Label(card,textvariable=var,style="Card.TLabel",foreground="#c4b5fd",font=("Segoe UI",13,"bold"),wraplength=200).pack(anchor="w")
        middle=ttk.Frame(body);middle.pack(fill="x",pady=4)
        left=ttk.Frame(middle,style="Card.TFrame",padding=8);right=ttk.Frame(middle,style="Card.TFrame",padding=8)
        self.sections=[left,right]
        ttk.Label(left,text="REFILL SETTINGS",style="Muted.TLabel",font=("Segoe UI",10,"bold")).pack(anchor="w")
        self.switch=ttk.Checkbutton(left,text="Auto Refill Bait",variable=app.vars["auto_refill_bait"],style="Toggle.TCheckbutton");self.switch.pack(fill="x",pady=4)
        self.controls={}
        for key,label in (("refill_mode","Mode"),("refill_rounds","Every N Rounds"),("refill_minutes","Every N Minutes"),("refill_input_method","L Input Method"),("refill_hold_ms","L Hold (10–1000 ms)"),("refill_focus_delay_ms","Focus Delay (ms)")):
            row=ttk.Frame(left,style="Card.TFrame");row.pack(fill="x",pady=2)
            ttk.Label(row,text=label,style="Card.TLabel").pack(side="left")
            choices={"refill_mode":("round","time"),"refill_input_method":REFILL_METHODS}
            entry=ttk.Combobox(row,textvariable=app.vars[key],values=choices[key],state="readonly",width=14) if key in choices else ttk.Entry(row,textvariable=app.vars[key],width=9,style="Pro.TEntry")
            entry.pack(side="right");self.controls[key]=entry
        ttk.Label(left,text="Inventory: L  /  Worm  /  MAX",style="Muted.TLabel").pack(anchor="w",pady=4)
        ttk.Label(left,text="เติมเหยื่อหลังจบรอบตกปลา ตั้งค่าแล้วกด Save ก่อนเริ่ม",style="Muted.TLabel",wraplength=240).pack(anchor="w")
        buttons=ttk.Frame(left,style="Card.TFrame");buttons.pack(fill="x",pady=(4,0))
        self.save_button=ttk.Button(buttons,text="Save",style="Accent.TButton",command=app.save);self.save_button.pack(side="left",fill="x",expand=True,padx=2)
        self.reset_button=ttk.Button(buttons,text="Reset Refill",command=self.reset);self.reset_button.pack(side="left",fill="x",expand=True,padx=2)
        ttk.Label(right,text="REFILL SEQUENCE",style="Muted.TLabel",font=("Segoe UI",10,"bold")).pack(anchor="w")
        for name,var in zip(STEPS,self.sequence):
            row=ttk.Frame(right,style="Card.TFrame");row.pack(fill="x",pady=2)
            ttk.Label(row,text=name,style="Card.TLabel",wraplength=220).pack(side="left")
            ttk.Label(row,textvariable=var,style="Muted.TLabel",width=7).pack(side="right")
        self.test_button=ttk.Button(right,text="Test Refill",style="Accent.TButton",command=app.start_refill_test);self.test_button.pack(fill="x",pady=(5,2))
        self.test_l_button=ttk.Button(right,text="Test L",command=lambda:app.start_refill_test(trunk_only=True));self.test_l_button.pack(fill="x",pady=2)
        ttk.Label(right,text="Test L: กด L ครั้งเดียว ตรวจสถานะท้ายรถต่อเนื่อง แล้วหยุด ไม่เติมเหยื่อ",style="Muted.TLabel",wraplength=240).pack(anchor="w")
        self.preview_button=ttk.Button(right,text="Offline Detection Preview",command=lambda:open_preview(app.root));self.preview_button.pack(fill="x",pady=2)
        self.stop_button=ttk.Button(right,text="Stop Test / F10",style="Stop.TButton",command=app.stop);self.stop_button.pack(fill="x")
        ttk.Label(right,textvariable=self.test_text,style="Muted.TLabel",wraplength=250).pack(anchor="w",pady=4)
        ttk.Label(right,text="ทดสอบจริง 1 ครั้ง: โปรแกรมสลับเข้าเกมเอง ให้ปิด Inventory ก่อนทดสอบ",style="Muted.TLabel",wraplength=240).pack(anchor="w")
        logcard=ttk.Frame(body,style="Card.TFrame",padding=7);logcard.pack(fill="x",pady=4)
        ttk.Label(logcard,text="REFILL LOG",style="Muted.TLabel",font=("Segoe UI",10,"bold")).pack(anchor="w")
        ttk.Label(logcard,text="Error images saved locally: FishingAuto / refill_debug (last error only)",style="Muted.TLabel",wraplength=260).pack(anchor="w")
        lf=ttk.Frame(logcard,style="Card.TFrame");lf.pack(fill="x")
        self.log=tk.Text(lf,height=6,width=35,bg="#151a2b",fg="#e8e9f4",wrap="word",state="disabled")
        scroll=ttk.Scrollbar(lf,orient="vertical",command=self.log.yview);scroll.pack(side="right",fill="y");self.log.pack(fill="both",expand=True);self.log.configure(yscrollcommand=scroll.set)
        grid_flow(stats,self.cards,3,2,2);grid_flow(middle,self.sections,2,2,2)
        def reflow(w,h):
            grid_flow(stats,self.cards,columns_for(w-8,self.cards,3),2,2)
            grid_flow(middle,self.sections,columns_for(w-8,self.sections,2),2,2)
        self.surface.callback=reflow;self.surface.bind_children()
    def reset(self):
        self.app.pro_settings.reset(REFILL_KEYS)
    def sync(self,locked,invalid,changed):
        for w in (self.switch,*self.controls.values(),self.reset_button):w.state(["disabled"] if locked else ["!disabled"])
        for k,w in self.controls.items():
            if k not in ("refill_mode","refill_input_method"):w.configure(style="ProInvalid.TEntry" if k in invalid else "ProChanged.TEntry" if k in changed else "Pro.TEntry")
        self.save_button.state(["disabled"] if locked or invalid or not changed else ["!disabled"])
        if not locked and not self.running:
            enabled=self.app.vars["auto_refill_bait"].get();self.status.set("READY" if enabled else "DISABLED")
            try:
                mode=self.app.vars["refill_mode"].get()
                self.next_text.set((self.app.vars["refill_rounds"].get()+" Rounds" if mode=="round" else self.app.vars["refill_minutes"].get()+" Min") if enabled else "—")
            except tk.TclError:self.next_text.set("—")
    def update_buttons(self,alive,testing,license_allowed,starting):
        for w in (self.test_button,self.test_l_button,self.preview_button):w.state(["disabled"] if alive or starting or not license_allowed else ["!disabled"])
        self.stop_button.state(["!disabled"] if testing and alive else ["disabled"])
    def append(self,message):
        self.log.configure(state="normal");self.log.insert("end",message+"\n")
        if int(self.log.index("end-1c").split(".")[0])>201:self.log.delete("1.0","2.0")
        self.log.see("end");self.log.configure(state="disabled")
    def event(self,data):
        kind=data["kind"]
        if kind=="schedule":
            self.next_text.set(data["next"]);return
        if kind=="begin":
            self.running=True;self.status.set("TESTING" if data["test"] else "REFILLING")
            if data["test"]:self.test_text.set("Running...")
            for v in self.sequence:v.set("WAIT")
            self.append("[TEST L]" if data.get("trunk_only") else "[TEST]" if data["test"] else "[AUTO]")
        elif kind=="focus":
            self.status.set("FOCUSING GAME");self.test_text.set(data["message"]);self.append(data["message"])
        elif kind=="diagnostic":self.append(data["message"])
        elif kind=="phase":
            message=data["message"];self.append(message)
            if message in PHASES:
                i=PHASES[message]
                for j in range(i):self.sequence[j].set("PASS")
                self.sequence[i].set("PASS" if i==len(STEPS)-1 or message=="Trunk open verified" else "ACTIVE")
        elif kind=="end":
            self.running=False;result=data["result"];self.status.set(result);self.last_result=result
            if data["test"]:self.test_text.set(result+" — "+data.get("message",""))
            if result=="PASS" and data.get("trunk_only"):
                self.sequence[0].set("PASS");self.sequence[1].set("PASS")
                for v in self.sequence[2:]:v.set("SKIP")
            elif result=="PASS":
                self.total+=1;self.tests+=int(data["test"]);self.auto+=int(not data["test"])
                self.total_text.set(str(self.total))
                for v in self.sequence:v.set("PASS")
            else:
                for v in self.sequence:
                    if v.get()=="ACTIVE":v.set(result)
            self.append(result+": "+data.get("message",""))
