"""FishingAuto Hybrid desktop UI; uses original App lifecycle."""
import tkinter as tk
from tkinter import ttk, messagebox
from collections import deque
import json, queue, time, os, pathlib
from graph_overlay import GraphOverlay
from unified_overlay import UnifiedGameOverlay
from independent_overlay import live_sample, render_game
from settings import DEFAULT, RANGES, ADVANCED
from release_version import VERSION
from approved_defaults import HIDDEN
from session_metrics import format_metrics
from overlay_preview import OverlayPreview
BG="#10131f"; PANEL="#202438"; FG="#e8e9f4"; MUTED="#a6acc6"; ACC="#a78bfa"
def install(App, root_path):
    original_poll=App.poll
    original_toggle=App.toggle
    original_overlay_error=App.overlay_error
    def overlay_error(self,msg):
        self.game_overlay_error=str(msg)
        original_overlay_error(self,msg)
    def start(self):
        if getattr(self,'starting',False) or (self.worker and self.worker.is_alive()):return
        self.starting=True
        try:
            if self.test_overlay_window is not None:
                self.test_overlay_window.destroy();self.test_overlay_window=None
            self.test_until=0.0
            self.test_button.configure(text="Test Overlay")
            self.preview.set_frame(None)
            self.vars['dry_run'].set(False)
            self.cfg['dry_run']=False
            # Original toggle validates and saves once, then creates and starts Engine.
            original_toggle(self)
        except Exception as exc:
            self.write("START ERROR: "+str(exc))
            self.status.set("ERROR: "+str(exc))
            messagebox.showerror("Start failed",str(exc),parent=self.root)
        finally:self.starting=False
    def toggle(self):
        if self.worker and self.worker.is_alive():
            self.stop();return
        start(self)
    def init(self):
        self.root=tk.Tk(); self.root.title(f"FishingAuto V{VERSION} | FishFisfSnakeSnake Studio")
        self.root.geometry("1060x760"); self.root.minsize(920,740); self.root.configure(bg=BG)
        self.q=queue.Queue(); self.engine=None; self.worker=None; self.cfg=DEFAULT.copy()
        try: self.cfg.update(json.loads((root_path/"config.json").read_text()))
        except (OSError,ValueError): pass
        self.graph_path=pathlib.Path(os.environ.get("LOCALAPPDATA",str(root_path)))/"FishingAuto"/"graph_settings.json"
        try: prefs=json.loads(self.graph_path.read_text(encoding="utf-8"))
        except (OSError,ValueError): prefs={}
        if not isinstance(prefs,dict):prefs={}
        self.display_graph=tk.BooleanVar(value=prefs.get("display_graph",True) is not False)
        self.display_statistics=tk.BooleanVar(value=prefs.get("display_statistics",True) is not False)
        position=prefs.get("position","Top Right")
        self.overlay_position=tk.StringVar(value=position if position in ("Top Left","Top Right","Bottom Left","Bottom Right") else "Top Right")
        opacity=prefs.get("opacity",85)
        self.overlay_opacity=tk.IntVar(value=opacity if type(opacity) is int and 20<=opacity<=100 else 85)
        self.graph_overlay=None
        self.last_overlay_enabled=None
        self.last_game_overlay_state=None
        self.game_overlay_error=''
        self.test_until=0.0
        self.test_overlay_window=None
        self.advanced=None; self.overlay=None; self.overlay_failed=False
        self.vars={k:(tk.BooleanVar(value=self.cfg[k]) if isinstance(v,bool) else tk.StringVar(value=str(self.cfg[k]))) for k,v in DEFAULT.items()}
        self.vars["dry_run"].set(False)
        self.cfg["dry_run"]=False
        style=ttk.Style(self.root); style.theme_use("clam")
        style.configure(".",background=BG,foreground=FG,font=("Segoe UI",10))
        style.configure("TFrame",background=BG); style.configure("Card.TFrame",background=PANEL)
        style.configure("Card.TLabel",background=PANEL,foreground=FG)
        style.configure("Muted.TLabel",background=PANEL,foreground=MUTED)
        style.configure("Metric.TLabel",background=PANEL,foreground=ACC,font=("Segoe UI",22,"bold"))
        style.configure("TButton",background="#333851",foreground=FG,padding=8)
        style.map("TButton",background=[("active","#51456f")])
        style.configure("Accent.TButton",background="#6946bd",foreground="white")
        style.configure("TEntry",fieldbackground="#30354a",foreground=FG,insertcolor=FG)
        style.configure("TCombobox",fieldbackground="#30354a",foreground=FG)
        style.map("TCombobox",fieldbackground=[("readonly","#30354a")],foreground=[("readonly",FG)])
        style.configure("TCheckbutton",background=PANEL,foreground=FG)
        style.configure("TNotebook",background=BG,borderwidth=0,bordercolor="#30354a",lightcolor=BG,darkcolor=BG)
        style.configure("TNotebook.Tab",background="#252a3c",padding=(14,8),width=12,bordercolor="#30354a",lightcolor="#30354a",darkcolor="#30354a")
        style.configure("Overlay.TCheckbutton",background=PANEL,foreground=FG,indicatorbackground="#151a2b",indicatorforeground=ACC,bordercolor="#41465a",lightcolor=PANEL,darkcolor=PANEL,padding=1)
        style.map("Overlay.TCheckbutton",background=[("active",PANEL)],foreground=[("disabled","#72788e"),("!disabled",FG)],indicatorbackground=[("selected","#6946bd"),("!selected","#151a2b")])
        style.configure("Overlay.Horizontal.TScale",background=PANEL,troughcolor="#151a2b",bordercolor=PANEL,lightcolor="#514078",darkcolor="#514078")
        style.map("TNotebook.Tab",background=[("selected","#514078")],foreground=[("selected","white")])
        outer=ttk.Frame(self.root,padding=14); outer.pack(fill="both",expand=True)
        head=ttk.Frame(outer); head.pack(fill="x")
        ttk.Label(head,text="FishingAuto",font=("Segoe UI",24,"bold"),foreground=ACC).pack(side="left")
        ttk.Label(head,text=f"V{VERSION} • FishFisfSnakeSnake Studio",foreground=MUTED).pack(side="right")
        self.status=tk.StringVar(value="READY / F10 START / STOP")
        ttk.Label(outer,textvariable=self.status,wraplength=900).pack(anchor="w",pady=5)
        actions=ttk.Frame(outer); actions.pack(fill="x",pady=(0,8))
        for label,fn,sty in [("START / F10",self.toggle,"Accent.TButton"),("Save settings",self.save,"TButton")]:
            button=ttk.Button(actions,text=label,command=fn,style=sty); button.pack(side="left",padx=(0,6))
            if label=="START / F10":self.start_button=button
        self.tabs=ttk.Notebook(outer); self.tabs.pack(fill="both",expand=True)
        def page(name):
            p=ttk.Frame(self.tabs,padding=10); self.tabs.add(p,text=name); return p
        dash=page("Dashboard"); tuning=page("Settings"); vision=page("Overlay"); logs=page("Logs")
        self.tuning_page=tuning
        def card(parent,title):
            p=ttk.Frame(parent,style="Card.TFrame",padding=12)
            ttk.Label(p,text=title,style="Muted.TLabel",font=("Segoe UI",10,"bold")).pack(anchor="w",pady=(0,6))
            return p
        self.stats=tk.StringVar(value="Success 0  |  Failed 0  |  Unknown 0  |  0s")
        self.metrics=[tk.StringVar(value=x) for x in ("0","0","0","--","00:00:00","--","--")]
        def update_metrics(*_):
            import re
            m=re.search(r"Success (\d+)\s*\|\s*Failed (\d+)\s*\|\s*Unknown (\d+)\s*\|\s*(\d+)s",self.stats.get())
            if not m:return
            s,f,u,t=map(int,m.groups()); vals=format_metrics(s,f,u,t)
            for var,val in zip(self.metrics,vals):var.set(val)
        self.stats.trace_add("write",update_metrics)
        metrics=ttk.Frame(dash); metrics.pack(fill="x")
        for i,name in enumerate(("Caught","Lost","Unknown","Win rate","Runtime","AVG TIME","FISH / HOUR")):
            p=card(metrics,name); p.grid(row=i//4,column=i%4,sticky="nsew",padx=3,pady=3); metrics.columnconfigure(i%4,weight=1)
            ttk.Label(p,textvariable=self.metrics[i],style="Metric.TLabel").pack(anchor="w")
        middle=ttk.Frame(dash); middle.pack(fill="both",expand=True,pady=8)
        live=card(middle,"LIVE VISION"); live.pack(side="left",fill="both",expand=True,padx=(0,5))
        self.tube=tk.Canvas(live,bg="#151a2b",height=245,width=310,highlightthickness=0); self.tube.pack(fill="both",expand=True)
        self.detection=tk.StringVar(value="Fish: -- | Bar: -- | State: READY")
        self.overlay_state=tk.StringVar(value="Overlay: standby")
        ttk.Label(live,textvariable=self.detection,style="Card.TLabel",wraplength=380).pack(anchor="w",pady=5)
        ttk.Label(live,textvariable=self.overlay_state,style="Muted.TLabel",wraplength=380).pack(anchor="w")
        quick=card(middle,"QUICK CONTROLS"); quick.pack(side="right",fill="both",expand=True,padx=(5,0))
        for k,label in [("auto_fishing","Auto Fishing"),("auto_minigame","Auto Minigame"),("auto_restart","Auto Restart"),("auto_recovery","Auto Recovery"),("debug","Debug View"),("show_overlay","Show overlay")]:
            if k not in HIDDEN:ttk.Checkbutton(quick,text=label,variable=self.vars[k]).pack(anchor="w",pady=4)
        ttk.Checkbutton(quick,text="Display Graph",variable=self.display_graph,command=self.apply_graph_display).pack(anchor="w",pady=4)
        ttk.Checkbutton(quick,text="Display Statistics",variable=self.display_statistics,command=self.apply_graph_display).pack(anchor="w",pady=4)
        ttk.Label(quick,text="Settings apply on next start. Overlay switches apply live.",style="Muted.TLabel",wraplength=250).pack(anchor="w",pady=8)
        # Tabbed tuning pages preserve every original variable and validated range.
        # All settings in one scrollable page.
        scroll=tk.Canvas(tuning,bg=BG,highlightthickness=0)
        sb=ttk.Scrollbar(tuning,orient="vertical",command=scroll.yview)
        scroll.configure(yscrollcommand=sb.set);sb.pack(side="right",fill="y");scroll.pack(side="left",fill="both",expand=True)
        body=ttk.Frame(scroll); wid=scroll.create_window((0,0),window=body,anchor="nw")
        body.bind("<Configure>",lambda e:scroll.configure(scrollregion=scroll.bbox("all")))
        scroll.bind("<Configure>",lambda e:scroll.itemconfigure(wid,width=e.width))
        def section(name,fields):
            p=card(body,name.upper());p.pack(fill="x",pady=4)
            # card heading is packed; use a separate grid container.
            inner=ttk.Frame(p,style="Card.TFrame");inner.pack(fill="x");p=inner
            p.columnconfigure(1,weight=1)
            for i,(k,label) in enumerate((k,label) for k,label in fields if k not in HIDDEN):
                ttk.Label(p,text=label).grid(row=i,column=0,sticky="w",pady=4,padx=(0,10))
                v=self.vars[k]
                entry=ttk.Combobox(p,textvariable=v,values=("LMB","SPACE"),state="readonly") if k=="minigame_control" else ttk.Entry(p,textvariable=v)
                entry.grid(row=i,column=1,sticky="ew",pady=4)
                if k in RANGES:
                    lo,hi=RANGES[k]; ttk.Label(p,text=f"{lo} – {hi}",foreground=MUTED).grid(row=i,column=2,padx=10)
            return p
        section("General",[("window","Window title contains"),("start_key","Start key (blank = manual)"),("minigame_control","Minigame input (hook LMB)"),("restart_delay","Restart delay (sec)"),("timeout","Timeout (sec)"),("fps","Target FPS")])
        section("Control",[("deadband","Deadband (px)"),("prediction","Prediction (sec)"),("control_strength","Control Strength")]+ADVANCED[:6])
        section("Thresholds",[("fish_threshold","Fish Threshold"),("bar_threshold","Bar Threshold"),("mini_threshold","Tube Threshold")])
        ttk.Label(body,text="Stop before tuning. Fish: component area; Bar: combined score; Tube: template score.",foreground=MUTED).pack(anchor="w",pady=6)
        ttk.Button(body,text="Restore advanced defaults",command=self.reset_advanced).pack(anchor="w")
        graph=card(dash,"POSITION TRACKING / LAST 5 SECONDS"); self.graph_card=graph; graph.pack(fill="x",pady=8)
        self.chart=tk.Canvas(graph,bg="#151a2b",height=125,highlightthickness=0); self.chart.pack(fill="x")
        self.history=deque(maxlen=180); self.last_stamp=None
        ttk.Label(graph,text="Pink: fish Y     Green: bar center Y",style="Muted.TLabel").pack(anchor="w")
        self.apply_graph_display(persist=False)
        self.overlay_page=vision
        controls=ttk.Frame(vision);controls.pack(fill="x")
        controls.columnconfigure(0,weight=1,uniform="overlay");controls.columnconfigure(1,weight=1,uniform="overlay")
        opts=card(controls,"GAME OVERLAY");opts.grid(row=0,column=0,sticky="nsew",padx=(0,4));self.game_overlay_card=opts
        ttk.Separator(opts).pack(fill="x",pady=(0,4))
        ttk.Checkbutton(opts,text="Enable Game Overlay",variable=self.vars["show_overlay"],style="Overlay.TCheckbutton").pack(anchor="w")
        self.overlay_checks=[]
        for k,label in [("overlay_tube","Tube"),("overlay_bar","Control Bar"),("overlay_fish","Fish Marker"),("overlay_deadband","Deadband"),("overlay_status","Status Text")]:
            cb=ttk.Checkbutton(opts,text=label,variable=self.vars[k],style="Overlay.TCheckbutton");cb.pack(anchor="w",padx=12);self.overlay_checks.append(cb)
        def enable_checks(*_):
            for cb in self.overlay_checks:cb.state(["!disabled"] if self.vars["show_overlay"].get() else ["disabled"])
        self.vars["show_overlay"].trace_add("write",enable_checks);enable_checks()
        self.test_button=ttk.Button(opts,text="Test Overlay",command=self.test_overlay);self.test_button.pack(fill="x",pady=(6,0))
        combined=card(controls,"GRAPH & STATISTICS");combined.grid(row=0,column=1,sticky="nsew",padx=(4,0));self.telemetry_card=combined
        ttk.Separator(combined).pack(fill="x",pady=(0,4))
        ttk.Checkbutton(combined,text="Display Graph",variable=self.display_graph,command=self.apply_graph_display,style="Overlay.TCheckbutton").pack(anchor="w")
        ttk.Checkbutton(combined,text="Display Statistics",variable=self.display_statistics,command=self.apply_graph_display,style="Overlay.TCheckbutton").pack(anchor="w")
        ttk.Label(combined,text="OVERLAY POSITION",style="Muted.TLabel").pack(anchor="w",pady=(4,2))
        corners=ttk.Frame(combined,style="Card.TFrame");corners.pack(fill="x")
        self.corner_buttons={}
        for i,p in enumerate(("Top Left","Top Right","Bottom Left","Bottom Right")):
            rb=tk.Radiobutton(corners,text=p,variable=self.overlay_position,value=p,indicatoron=False,bg="#151a2b",fg=FG,selectcolor="#514078",activebackground="#514078",activeforeground=FG,relief="flat",borderwidth=0,highlightthickness=0,pady=4,command=self.apply_graph_display)
            rb.grid(row=i//2,column=i%2,sticky="ew",padx=2,pady=2);corners.columnconfigure(i%2,weight=1);self.corner_buttons[p]=rb
        opacity_row=ttk.Frame(combined,style="Card.TFrame");opacity_row.pack(fill="x",pady=(4,0))
        ttk.Label(opacity_row,text="OPACITY (20–100%)",style="Muted.TLabel").pack(side="left")
        self.opacity_text=tk.StringVar(value=f"{self.overlay_opacity.get()}%")
        ttk.Label(opacity_row,textvariable=self.opacity_text,style="Card.TLabel").pack(side="right")
        self.overlay_opacity.trace_add("write",lambda *_:self.opacity_text.set(f"{self.overlay_opacity.get()}%"))
        self.opacity_scale=ttk.Scale(combined,from_=20,to=100,variable=self.overlay_opacity,style="Overlay.Horizontal.TScale",command=lambda v:self.apply_graph_display())
        self.opacity_scale.pack(fill="x",pady=(2,0))
        preview_card=ttk.Frame(vision,style="Card.TFrame",padding=8);preview_card.pack(fill="both",expand=True,pady=(8,0))
        preview_head=ttk.Frame(preview_card,style="Card.TFrame");preview_head.pack(fill="x")
        ttk.Label(preview_head,text="OVERLAY PREVIEW",style="Muted.TLabel",font=("Segoe UI",10,"bold")).pack(side="left")
        self.preview_mode=tk.StringVar(value="SIMULATION / 1920 × 1080")
        ttk.Label(preview_head,textvariable=self.preview_mode,style="Muted.TLabel").pack(side="right")
        foot=ttk.Frame(preview_card,style="Card.TFrame");foot.pack(side="bottom",fill="x",pady=(4,0))
        ttk.Label(foot,textvariable=self.overlay_state,style="Muted.TLabel").pack(side="left")
        ttk.Label(foot,textvariable=self.detection,style="Muted.TLabel").pack(side="right")
        self.preview=OverlayPreview(preview_card,self,self.preview_mode);self.preview.pack(fill="both",expand=True,pady=(4,0))
        self.log=tk.Text(logs,bg="#151a2b",fg=FG,insertbackground=FG,wrap="word",height=12); self.log.pack(fill="both",expand=True)
        self.old={121:False}; self.root.after(40,self.poll); self.root.protocol("WM_DELETE_WINDOW",self.close)
    def apply_graph_display(self,persist=True):
        if self.display_graph.get() or self.display_statistics.get():
            if self.graph_overlay is None:
                try:self.graph_overlay=GraphOverlay(self.root)
                except Exception as exc:
                    self.display_graph.set(False);self.display_statistics.set(False)
                    messagebox.showwarning("Graph Overlay",str(exc),parent=self.root)
        elif self.graph_overlay is not None:
            self.graph_overlay.destroy()
            self.graph_overlay=None
        if persist:
            try:
                self.graph_path.parent.mkdir(parents=True,exist_ok=True)
                tmp=self.graph_path.with_suffix(".tmp")
                tmp.write_text(json.dumps({"display_graph":self.display_graph.get(),"display_statistics":self.display_statistics.get(),"position":self.overlay_position.get(),"opacity":self.overlay_opacity.get()}),encoding="utf-8")
                os.replace(tmp,self.graph_path)
            except OSError as exc:
                messagebox.showwarning("Graph settings","Could not save graph preference: "+str(exc),parent=self.root)
    def test_overlay(self):
        if self.worker and self.worker.is_alive():
            self.write("TEST OVERLAY: Stop engine first");return
        if self.test_overlay_window is not None:
            self.test_overlay_window.destroy();self.test_overlay_window=None;self.test_until=0;self.test_button.configure(text="Test Overlay");return
        self.test_overlay_window=UnifiedGameOverlay(self.root,None)
        self.test_until=time.monotonic()+5
        self.test_button.configure(text="Stop Test")
        self.write("TEST OVERLAY: sample only, no engine input")
        try:
            self.test_overlay_window.draw(dict(left=self.root.winfo_rootx(),top=self.root.winfo_rooty(),width=self.root.winfo_width(),height=self.root.winfo_height()),dict(state="mini",fish=480,bar=(430,530)),5,"TEST",{k:self.vars[k].get() for k in ("show_overlay","overlay_tube","overlay_bar","overlay_fish","overlay_deadband","overlay_status")})
        except Exception as exc:
            self.test_overlay_window.destroy();self.test_overlay_window=None
            self.test_button.configure(text="Test Overlay")
            self.write("TEST OVERLAY ERROR: "+str(exc))
    def render(self):
        from main import U
        now=time.monotonic()
        if self.test_overlay_window is not None and now>=self.test_until:
            self.test_overlay_window.destroy();self.test_overlay_window=None
            self.test_button.configure(text="Test Overlay")
            self.write("TEST OVERLAY: ended")
        sample,reason=live_sample(self.engine,self.worker,U.GetForegroundWindow,now)
        if sample is None:self.preview.set_frame(None)
        render_game(self,sample,reason,lambda:UnifiedGameOverlay(self.root,U))
        if sample:
            _,_,result,action,_=sample
            fish=result["fish"];bar=result["bar"]
            self.detection.set(f"Fish: {fish} | Bar: {bar} | {result['state'].upper()} | {action}")
        else:self.detection.set("Fish: -- | Bar: -- | "+reason)
        c=self.tube; c.delete("all"); w=max(c.winfo_width(),100); h=max(c.winfo_height(),100); x=w/2
        c.create_rectangle(x-23,12,x+23,h-12,outline="#67e8f9",fill="#193b50",width=2)
        def y(v):return 12+(max(265,min(805,v))-265)/540*(h-24)
        if sample and sample[2]["state"]=="mini":
            r=sample[2]; fish=r["fish"]; bar=r["bar"]
            if bar is not None:c.create_rectangle(x-18,y(bar[0]),x+18,y(bar[1]),outline="#86efac",fill="#26584d",width=2)
            if fish is not None:c.create_oval(x-7,y(fish)-7,x+7,y(fish)+7,fill="#fda4af",outline="")
            if sample[4]!=self.last_stamp:
                self.history.append((now,fish,None if bar is None else sum(bar)/2)); self.last_stamp=sample[4]
        else:
            c.create_text(x,h/2,text="WAITING",fill=MUTED)
            if self.history and self.history[-1][1:]!=(None,None):self.history.append((now,None,None))
        while self.history and now-self.history[0][0]>5:self.history.popleft()
        if self.graph_overlay is not None:
            try:
                rect=sample[1] if sample else None
                self.graph_overlay.draw(self.history,now,rect,show_graph=self.display_graph.get(),stats=tuple(v.get() for v in self.metrics) if self.display_statistics.get() else None,position=self.overlay_position.get(),opacity=self.overlay_opacity.get())
            except Exception as exc:
                self.graph_overlay.destroy();self.graph_overlay=None
                self.display_graph.set(False);self.display_statistics.set(False)
                self.write("GRAPH OVERLAY ERROR: "+str(exc))
                self.apply_graph_display()
        g=self.chart; g.delete("all"); gw=max(g.winfo_width(),100); gh=max(g.winfo_height(),80)
        for j in range(5):g.create_line(0,j*(gh-1)/4,gw,j*(gh-1)/4,fill="#30354a")
        for idx,col in [(1,"#fda4af"),(2,"#86efac")]:
            last=None
            for p in self.history:
                if p[idx] is None:last=None;continue
                point=(gw*(1-(now-p[0])/5),(p[idx]-265)/540*(gh-1))
                if last:g.create_line(*last,*point,fill=col,width=2)
                last=point
    def poll(self):
        enabled=self.vars['show_overlay'].get()
        if enabled and self.last_overlay_enabled is False and self.overlay_failed:
            if self.overlay:self.overlay.destroy();self.overlay=None
            self.overlay_failed=False
            self.write('Game overlay retry requested')
        self.last_overlay_enabled=enabled
        original_poll(self)
        self.render()
        self.start_button.configure(text='STOP / F10' if self.worker and self.worker.is_alive() else 'START / F10',state='disabled' if getattr(self,'starting',False) else 'normal')
    # The legacy poll still handles hotkeys, events and errors; both overlays render from one snapshot.
    App.update_overlay=lambda self,*args,**kwargs:None
    App.test_overlay=test_overlay
    App.overlay_error=overlay_error
    App.start_live=start
    App.toggle=toggle
    App.__init__=init
    App.poll=poll
    App.render=render
    App.apply_graph_display=apply_graph_display
    App.open_advanced=lambda self:self.tabs.select(self.tuning_page)
