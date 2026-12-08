"""FishingAuto Hybrid desktop UI; uses original App lifecycle."""
import tkinter as tk
from tkinter import ttk, messagebox
from collections import deque
import json, queue, time, os, pathlib, threading
from graph_overlay import GraphOverlay
from unified_overlay import UnifiedGameOverlay
from independent_overlay import live_sample, render_game
from settings import DEFAULT, RANGES, ADVANCED
from release_version import VERSION
from approved_defaults import HIDDEN
from session_metrics import format_metrics
from overlay_preview import OverlayPreview
from modern_ui import install_toggle_style, engine_state, STATE_COLORS
from pro_settings import ProSettings
from refill_panel import RefillPanel
from settings import validate
from adaptive_display import AdaptiveDisplay
from responsive_ui import ScrollSurface, grid_flow, columns_for
from app_storage import config_path, read_config, data_dir
from app_logging import LogStore
from log_viewer import LogViewer
from appearance import AppearanceManager
from update_control import UpdateControl
BG="#10131f"; PANEL="#202438"; FG="#e8e9f4"; MUTED="#a6acc6"; ACC="#a78bfa"
def install(App, root_path):
    original_poll=App.poll
    original_toggle=App.toggle
    original_save=App.save
    original_close=App.close
    original_overlay_error=App.overlay_error
    def overlay_error(self,msg):
        self.game_overlay_error=str(msg)
        original_overlay_error(self,msg)
    def start(self):
        if getattr(self,'template_recording',False) or getattr(self,'starting',False) or (self.worker and self.worker.is_alive()):return
        if not getattr(self,'license_allowed',True):return
        if self.pro_settings.invalid:
            self.pro_settings.reveal_invalid();self.write('START blocked: invalid settings');return
        self.starting=True
        self.status.set('STARTING')
        self.update_engine_status(None)
        try:
            if self.test_overlay_window is not None:
                self.test_overlay_window.destroy();self.test_overlay_window=None
            self.test_until=0.0
            self.test_button.configure(text=self.tr("Test Overlay"))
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
        self.update_engine_status(None)
    def start_refill_test(self,trunk_only=False):
        if getattr(self,"template_recording",False) or self.starting or (self.worker and self.worker.is_alive()) or not self.license_allowed:return
        if self.pro_settings.invalid:self.pro_settings.reveal_invalid();return
        from main import Engine
        try:
            cfg=validate({k:v.get() for k,v in self.vars.items()})
            if self.test_overlay_window is not None:
                self.test_overlay_window.destroy();self.test_overlay_window=None;self.test_until=0;self.test_button.configure(text=self.tr("Test Overlay"))
            self.refill_testing=True
            self.engine=Engine(cfg,self.q);self.engine.refill_trunk_only=trunk_only;self.worker=threading.Thread(target=self.engine.run_refill_test,daemon=True)
            self.worker.start()
            self.status.set(("TEST L" if trunk_only else "REFILL TEST")+" | Activating game")
        except Exception as exc:
            self.refill_testing=False;self.refill_panel.event(dict(kind="end",test=True,result="FAIL",message=str(exc)))
            self.write("REFILL TEST ERROR: "+str(exc))
        self.update_engine_status(None)
    def toggle(self):
        if self.worker and self.worker.is_alive():
            self.stop();return
        start(self)
    def save(self):
        if self.worker and self.worker.is_alive():return False
        if self.pro_settings.invalid:
            self.pro_settings.reveal_invalid();return False
        ok=original_save(self)
        if ok:self.pro_settings.refresh()
        return ok
    def init(self):
        self.root=tk.Tk(); self.root.title(f"FishingAuto V{VERSION} | FishFisfSnakeSnake Studio")
        self.display_layout=AdaptiveDisplay(self.root,"user",(1060,760),(640,460)); self.root.configure(bg=BG)
        self.q=queue.Queue(); self.engine=None; self.worker=None; self.cfg=DEFAULT.copy();self.refill_testing=False;self.starting=False
        try: self.cfg.update(read_config(config_path(root_path)))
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
        self.toggle_images=install_toggle_style(self.root,style)
        style.configure("Stop.TButton",background="#9f354d",foreground="white")
        style.map("Stop.TButton",background=[("active","#b4445c")])
        outer=ttk.Frame(self.root,padding=8); outer.pack(fill="both",expand=True)
        head=ttk.Frame(outer); head.pack(fill="x")
        ttk.Label(head,text="FishingAuto",font=("Segoe UI",24,"bold"),foreground=ACC).pack(side="left")
        self.language_button=ttk.Button(head,width=4,command=lambda:self.appearance.toggle_language())
        self.language_button.pack(side="right",padx=(8,0))
        ttk.Label(head,text=f"V{VERSION} • FishFisfSnakeSnake Studio",foreground=MUTED).pack(side="right")
        self.status=tk.StringVar(value="READY / F10 START / STOP")
        self.engine_state=tk.StringVar(value="STOPPED")
        self.engine_detail=tk.StringVar(value="Engine stopped - ready to start")
        self.engine_runtime=tk.StringVar(value="00:00:00")
        actions=ttk.Frame(outer,style="Card.TFrame",padding=(8,4));actions.pack(fill="x",pady=(4,4));self.header_actions=actions
        self.status_dot=tk.Canvas(actions,width=40,height=40,bg=PANEL,highlightthickness=0)
        self.status_dot.grid(row=0,column=0,padx=(0,4),sticky="w")
        status_info=ttk.Frame(actions,style="Card.TFrame");status_info.grid(row=0,column=1,sticky="ew");actions.columnconfigure(1,weight=1)
        self.state_label=ttk.Label(status_info,textvariable=self.engine_state,style="Card.TLabel",font=("Segoe UI",16,"bold"),foreground=STATE_COLORS["STOPPED"]);self.state_label.pack(anchor="w")
        ttk.Label(status_info,textvariable=self.engine_detail,style="Muted.TLabel",wraplength=170).pack(anchor="w")
        self.global_save=ttk.Button(actions,text="Save settings",command=self.save);self.global_save.grid(row=0,column=5,padx=3,sticky="e")
        self.start_button=ttk.Button(actions,text="START / F10",command=self.toggle,style="Accent.TButton",width=15);self.start_button.grid(row=0,column=4,padx=3,sticky="e")
        runtime=ttk.Frame(actions,style="Card.TFrame");runtime.grid(row=0,column=3,padx=4)
        ttk.Label(runtime,text="RUNTIME",style="Muted.TLabel").pack(anchor="e")
        ttk.Label(runtime,textvariable=self.engine_runtime,style="Card.TLabel",font=("Segoe UI",12,"bold")).pack(anchor="e")
        self.license_allowed=True
        self.license_value=tk.StringVar(value="Not connected")
        self.license_expiry=tk.StringVar(value="License check pending")
        self.license_panel=ttk.Frame(actions,style="Card.TFrame",padding=(6,0));self.license_panel.grid(row=0,column=2,padx=4,sticky="w")
        lh=ttk.Frame(self.license_panel,style="Card.TFrame");lh.pack(fill="x")
        ttk.Label(lh,text="LICENSE REMAINING",style="Muted.TLabel",font=("Segoe UI",8)).pack(side="left")
        self.license_refresh=ttk.Button(lh,text="Sync",width=4,style="Pro.TButton",state="disabled");self.license_refresh.pack(side="right",padx=(5,0))
        self.license_value_label=ttk.Label(self.license_panel,textvariable=self.license_value,style="Card.TLabel",font=("Segoe UI",13,"bold"),foreground=ACC);self.license_value_label.pack(anchor="w")
        ttk.Label(self.license_panel,textvariable=self.license_expiry,style="Muted.TLabel",font=("Segoe UI",8)).pack(anchor="w")
        self.tabs=ttk.Notebook(outer); self.tabs.pack(fill="both",expand=True)
        def page(name):
            p=ttk.Frame(self.tabs,padding=5); self.tabs.add(p,text=name); return p
        dash=page("Dashboard"); tuning=page("Settings"); self.refill_page=page("Refill"); vision=page("Overlay"); self.theme_page=page("Theme"); logs=page("Logs")
        self.dashboard_page=dash;self.overlay_page=vision
        self.dash_scroll=ScrollSurface(dash);self.dash_scroll.pack(fill="both",expand=True);dash=self.dash_scroll.body;self.dashboard_content=dash
        self.overlay_scroll=ScrollSurface(vision);self.overlay_scroll.pack(fill="both",expand=True);vision=self.overlay_scroll.body
        self.tuning_page=tuning
        def card(parent,title):
            p=ttk.Frame(parent,style="Card.TFrame",padding=7)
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
        metric_cards=[]
        for i,name in enumerate(("Caught","Lost","Unknown","Win rate","Runtime","AVG TIME","FISH / HOUR")):
            p=card(metrics,name);metric_cards.append(p); p.grid(row=i//4,column=i%4,sticky="nsew",padx=3,pady=3); metrics.columnconfigure(i%4,weight=1)
            ttk.Label(p,textvariable=self.metrics[i],style="Metric.TLabel").pack(anchor="w")
        middle=ttk.Frame(dash); middle.pack(fill="both",expand=True,pady=8)
        middle.columnconfigure(0,weight=3);middle.columnconfigure(1,weight=1,minsize=200);middle.rowconfigure(0,weight=1)
        self.detection=tk.StringVar(value="Fish: -- | Bar: -- | State: READY")
        self.overlay_state=tk.StringVar(value="Overlay: standby")
        preview_card=ttk.Frame(middle,style="Card.TFrame",padding=10);preview_card.grid(row=0,column=0,sticky="nsew",padx=(0,5));self.preview_card=preview_card
        preview_head=ttk.Frame(preview_card,style="Card.TFrame");preview_head.pack(fill="x")
        ttk.Label(preview_head,text="OVERLAY PREVIEW",style="Muted.TLabel",font=("Segoe UI",10,"bold")).pack(side="left")
        self.preview_mode=tk.StringVar(value="SIMULATION / 1920 × 1080")
        ttk.Label(preview_head,textvariable=self.preview_mode,style="Muted.TLabel").pack(side="right")
        foot=ttk.Frame(preview_card,style="Card.TFrame");foot.pack(side="bottom",fill="x",pady=(4,0))
        ttk.Label(foot,textvariable=self.overlay_state,style="Muted.TLabel",wraplength=540).pack(anchor="w")
        ttk.Label(foot,textvariable=self.detection,style="Muted.TLabel",wraplength=540).pack(anchor="w")
        self.preview=OverlayPreview(preview_card,self,self.preview_mode);self.preview.pack(fill="both",expand=True,pady=(4,0))
        quick=card(middle,"QUICK CONTROLS");quick.grid(row=0,column=1,sticky="nsew",padx=(5,0));self.quick_card=quick
        self.quick_switches={}
        for k,label in [("auto_fishing","Auto Fishing"),("auto_minigame","Auto Minigame"),("show_overlay","Show Overlay")]:
            cb=ttk.Checkbutton(quick,text=label,variable=self.vars[k],style="Toggle.TCheckbutton");cb.pack(fill="x",pady=3);self.quick_switches[k]=cb
        for k,label,var in [("display_graph","Display Graph",self.display_graph),("display_statistics","Display Statistics",self.display_statistics)]:
            cb=ttk.Checkbutton(quick,text=label,variable=var,command=self.apply_graph_display,style="Toggle.TCheckbutton");cb.pack(fill="x",pady=3);self.quick_switches[k]=cb
        ttk.Label(quick,text="Settings apply on next start. Overlay switches apply live.",style="Muted.TLabel",wraplength=210).pack(anchor="w",pady=8)
        self.refill_panel=RefillPanel(self.refill_page,self);self.refill_panel.pack(fill='both',expand=True)
        self.pro_settings=ProSettings(tuning,self)
        self.pro_settings.pack(fill="both",expand=True)
        self.history=deque(maxlen=180); self.last_stamp=None
        self.apply_graph_display(persist=False)
        controls=ttk.Frame(vision);controls.pack(fill="x")
        controls.columnconfigure(0,weight=1,uniform="overlay");controls.columnconfigure(1,weight=1,uniform="overlay")
        opts=card(controls,"GAME OVERLAY");opts.grid(row=0,column=0,sticky="nsew",padx=(0,4));self.game_overlay_card=opts
        ttk.Separator(opts).pack(fill="x",pady=(0,4))
        self.game_switch=ttk.Checkbutton(opts,text="Enable Game Overlay",variable=self.vars["show_overlay"],style="Toggle.TCheckbutton");self.game_switch.pack(fill="x",pady=3)
        self.overlay_checks=[]
        for k,label in [("overlay_tube","Tube"),("overlay_bar","Control Bar"),("overlay_fish","Fish Marker"),("overlay_deadband","Deadband"),("overlay_status","Status Text")]:
            cb=ttk.Checkbutton(opts,text=label,variable=self.vars[k],style="Toggle.TCheckbutton");cb.pack(fill="x",padx=12,pady=3);self.overlay_checks.append(cb)
        def enable_checks(*_):
            for cb in self.overlay_checks:cb.state(["!disabled"] if self.vars["show_overlay"].get() else ["disabled"])
        self.vars["show_overlay"].trace_add("write",enable_checks);enable_checks()
        self.test_button=ttk.Button(opts,text="Test Overlay",command=self.test_overlay);self.test_button.pack(fill="x",pady=(6,0))
        from template_capture import open_template_capture
        ttk.Button(opts,text="Capture Personal Template",command=lambda:open_template_capture(self)).pack(fill="x",pady=(4,0))
        combined=card(controls,"GRAPH & STATISTICS");combined.grid(row=0,column=1,sticky="nsew",padx=(4,0));self.telemetry_card=combined
        ttk.Separator(combined).pack(fill="x",pady=(0,4))
        ttk.Checkbutton(combined,text="Display Graph",variable=self.display_graph,command=self.apply_graph_display,style="Toggle.TCheckbutton").pack(fill="x",pady=3)
        ttk.Checkbutton(combined,text="Display Statistics",variable=self.display_statistics,command=self.apply_graph_display,style="Toggle.TCheckbutton").pack(fill="x",pady=3)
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
        self.log_store=LogStore(data_dir()/"logs"/"diagnostic.log")
        self.log_viewer=LogViewer(logs,self.log_store);self.log_viewer.pack(fill="both",expand=True);self.log=self.log_viewer.text
        self.root.bind("<Destroy>",lambda e:self.log_store.close() if e.widget is self.root else None,add="+")
        self.old={121:False}; self.poll_after=self.root.after(40,self.poll); self.root.protocol("WM_DELETE_WINDOW",self.close)
        def cancel_poll(event):
            if event.widget is self.root and self.poll_after is not None:
                try:self.root.after_cancel(self.poll_after)
                except tk.TclError:pass
                self.poll_after=None
        self.root.bind("<Destroy>",cancel_poll,add="+")
        self._header_compact=None
        def header_reflow(event=None):
            width=actions.winfo_width()
            if width<2:return
            needed=sum(w.winfo_reqwidth() for w in (self.status_dot,status_info,self.license_panel,runtime,self.start_button,self.global_save))+50
            compact=width<needed
            if compact==self._header_compact:return
            self._header_compact=compact
            for i in range(6):actions.columnconfigure(i,weight=0,minsize=0)
            actions.columnconfigure(1,weight=1)
            if compact:
                status_info.grid_configure(row=0,column=1,columnspan=3)
                runtime.grid_configure(row=0,column=4,columnspan=2,sticky="e")
                self.license_panel.grid_configure(row=1,column=0,columnspan=3,sticky="w")
                self.start_button.grid_configure(row=1,column=3,columnspan=2,sticky="e")
                self.global_save.grid_configure(row=1,column=5,sticky="e")
            else:
                status_info.grid_configure(row=0,column=1,columnspan=1)
                runtime.grid_configure(row=0,column=3,columnspan=1)
                self.license_panel.grid_configure(row=0,column=2,columnspan=1)
                self.start_button.grid_configure(row=0,column=4,columnspan=1)
                self.global_save.grid_configure(row=0,column=5)
        actions.bind("<Configure>",header_reflow,add="+")
        self.license_panel.bind("<Configure>",header_reflow,add="+")
        def dash_reflow(w,h):
            grid_flow(metrics,metric_cards,columns_for(w,metric_cards,7),2,2)
            stacked=w<max(620,preview_card.winfo_reqwidth()+quick.winfo_reqwidth()+12)
            middle.columnconfigure(0,weight=3);middle.columnconfigure(1,weight=0 if stacked else 1,minsize=0)
            preview_card.grid_configure(row=0,column=0,columnspan=2 if stacked else 1,padx=(0,0 if stacked else 5))
            quick.grid_configure(row=1 if stacked else 0,column=0 if stacked else 1,columnspan=2 if stacked else 1,padx=(0 if stacked else 5,0),pady=(4,0) if stacked else 0)
        def overlay_reflow(w,h):
            stacked=w<max(580,opts.winfo_reqwidth()+combined.winfo_reqwidth()+12)
            controls.columnconfigure(1,weight=0 if stacked else 1,uniform="" if stacked else "overlay")
            controls.columnconfigure(0,weight=1,uniform="" if stacked else "overlay")
            opts.grid_configure(row=0,column=0,columnspan=2 if stacked else 1,padx=(0,0 if stacked else 4))
            combined.grid_configure(row=1 if stacked else 0,column=0 if stacked else 1,columnspan=2 if stacked else 1,padx=(0 if stacked else 4,0),pady=(4,0) if stacked else 0)
        self.dash_scroll.callback=dash_reflow;self.overlay_scroll.callback=overlay_reflow
        self.dash_scroll.bind_children();self.overlay_scroll.bind_children()
        def adaptive_style(ratio):
            compact=ratio<.95
            style.configure("TNotebook.Tab",padding=(7,4) if compact else (12,6),width=8 if compact else 10)
            style.configure("TButton",padding=4 if compact else 6)
            install_toggle_style(self.root,style,existing=self.toggle_images,palette=getattr(self,"appearance",None).mapping() if hasattr(self,"appearance") else None)
            header_reflow()
            for surface in (self.dash_scroll,self.overlay_scroll,self.refill_panel.surface):
                surface.last_width=None;surface.queue()
            self.pro_settings.reflow()
        self.display_layout.finish(adaptive_style)
        self.updater=UpdateControl(self)
        self.appearance=AppearanceManager(self,self.theme_page)
        self.update_engine_status(None)
        import sys
        if getattr(sys,'frozen',False):self.root.after(2000,lambda:self.updater.check())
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
            self.test_overlay_window.destroy();self.test_overlay_window=None;self.test_until=0;self.test_button.configure(text=self.tr("Test Overlay"));return
        self.test_overlay_window=UnifiedGameOverlay(self.root,None)
        self.test_until=time.monotonic()+5
        self.test_button.configure(text=self.tr("Stop Test"))
        self.write("TEST OVERLAY: sample only, no engine input")
        try:
            self.test_overlay_window.draw(dict(left=self.root.winfo_rootx(),top=self.root.winfo_rooty(),width=self.root.winfo_width(),height=self.root.winfo_height()),dict(state="mini",fish=480,bar=(430,530)),5,"TEST",{k:self.vars[k].get() for k in ("show_overlay","overlay_tube","overlay_bar","overlay_fish","overlay_deadband","overlay_status")})
        except Exception as exc:
            self.test_overlay_window.destroy();self.test_overlay_window=None
            self.test_button.configure(text=self.tr("Test Overlay"))
            self.write("TEST OVERLAY ERROR: "+str(exc))
    def render(self):
        from main import U
        now=time.monotonic()
        if self.test_overlay_window is not None and now>=self.test_until:
            self.test_overlay_window.destroy();self.test_overlay_window=None
            self.test_button.configure(text=self.tr("Test Overlay"))
            self.write("TEST OVERLAY: ended")
        sample,reason=live_sample(self.engine,self.worker,U.GetForegroundWindow,now)
        if sample is None:self.preview.set_frame(None)
        render_game(self,sample,reason,lambda:UnifiedGameOverlay(self.root,U))
        if sample:
            _,_,result,action,_=sample
            fish=result["fish"];bar=result["bar"]
            self.detection.set(f"Fish: {fish} | Bar: {bar} | {result['state'].upper()} | {action}")
        else:self.detection.set("Fish: -- | Bar: -- | "+reason)
        if sample and sample[2]["state"]=="mini":
            r=sample[2];fish=r["fish"];bar=r["bar"]
            if sample[4]!=self.last_stamp:
                self.history.append((now,fish,None if bar is None else sum(bar)/2));self.last_stamp=sample[4]
        elif self.history and self.history[-1][1:]!=(None,None):
            self.history.append((now,None,None))
        self.update_engine_status(sample)
        while self.history and now-self.history[0][0]>5:self.history.popleft()
        if self.graph_overlay is not None:
            try:
                rect=sample[1] if sample else None
                stats = None
                if self.display_statistics.get():
                    stats = tuple(v.get() for v in self.metrics) + (self.refill_panel.next_text.get(),)
                self.graph_overlay.draw(self.history,now,rect,show_graph=self.display_graph.get(),stats=stats,position=self.overlay_position.get(),opacity=self.overlay_opacity.get(),colors=self.appearance.graph_colors)
            except Exception as exc:
                self.graph_overlay.destroy();self.graph_overlay=None
                self.display_graph.set(False);self.display_statistics.set(False)
                self.write("GRAPH OVERLAY ERROR: "+str(exc))
                self.apply_graph_display()
    def update_engine_status(self,sample):
        alive=bool(self.worker and self.worker.is_alive())
        stopping=bool(alive and self.engine and self.engine.stop.is_set())
        state,detail=engine_state(getattr(self,"starting",False),alive,stopping,sample is not None,self.status.get())
        if not alive:self.refill_testing=False
        if alive and (self.refill_testing or str(self.status.get()).startswith('REFILLING BAIT')) and not stopping:
            state='RUNNING';detail=self.status.get()
        self.engine_state.set(state);self.engine_detail.set(detail)
        color=self.ui_color(STATE_COLORS[state]);self.state_label.configure(foreground=color)
        self.status_dot.delete("all")
        if state=="RUNNING":
            import math
            radius=14+2*math.sin(time.monotonic()*4)
            self.status_dot.create_oval(20-radius,20-radius,20+radius,20+radius,outline="#27533d",width=3)
        self.status_dot.create_oval(12,12,28,28,fill=color,outline="")
        self.start_button.configure(text=self.tr("STOP / F10" if alive else "START / F10"),style="Stop.TButton" if alive else "Accent.TButton",state="disabled" if getattr(self,"starting",False) or (not alive and (self.pro_settings.invalid or not self.license_allowed)) else "normal")
        self.pro_settings.set_locked(alive or getattr(self,"starting",False))
        self.refill_panel.update_buttons(alive,self.refill_testing,self.license_allowed,self.starting)
        self.global_save.state(["disabled"] if alive or getattr(self,"starting",False) or self.pro_settings.invalid else ["!disabled"])
        started=getattr(self.engine,"started",None)
        if alive and isinstance(started,(float,int)):
            t=max(0,int(time.monotonic()-started));self.engine_runtime.set(f"{t//3600:02}:{t//60%60:02}:{t%60:02}")
        else:self.engine_runtime.set(self.metrics[4].get())
    def poll(self):
        enabled=self.vars['show_overlay'].get()
        if enabled and self.last_overlay_enabled is False and self.overlay_failed:
            if self.overlay:self.overlay.destroy();self.overlay=None
            self.overlay_failed=False
            self.write('Game overlay retry requested')
        self.last_overlay_enabled=enabled
        original_poll(self)
        self.render()
    # The legacy poll still handles hotkeys, events and errors; both overlays render from one snapshot.
    App.update_overlay=lambda self,*args,**kwargs:None
    App.test_overlay=test_overlay
    App.overlay_error=overlay_error
    def close(self):
        self.display_layout.save()
        original_close(self)
    def write(self,message,source=None,level=None):
        self.log_store.add(message,source,level)
    App.tr=lambda self,s:self.appearance.tr(s) if hasattr(self,'appearance') else str(s)
    App.ui_color=lambda self,c:self.appearance.color(c) if hasattr(self,'appearance') else c
    App.write=write
    App.close=close
    App.start_refill_test=start_refill_test
    App.save=save
    App.start_live=start
    App.toggle=toggle
    App.__init__=init
    App.poll=poll
    App.render=render
    App.update_engine_status=update_engine_status
    App.apply_graph_display=apply_graph_display
    App.open_advanced=lambda self:self.tabs.select(self.tuning_page)
