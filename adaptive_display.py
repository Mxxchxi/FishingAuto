"""Windows DPI/work-area management. UI scale never enters capture coordinates."""
import ctypes as C
from ctypes import wintypes as W
from contextlib import contextmanager
from dataclasses import dataclass
import json, os, pathlib, sys
import tkinter as tk
from tkinter import ttk, font as tkfont

def _user32():
    return C.WinDLL("user32",use_last_error=True)
def _fn(dll,name,args,result):
    f=getattr(dll,name);f.argtypes=args;f.restype=result;return f

def enable_dpi_awareness():
    if sys.platform!="win32":return "non-windows"
    u=_user32()
    try:
        if _fn(u,"SetProcessDpiAwarenessContext",[C.c_void_p],W.BOOL)(C.c_void_p(-4)):return "per-monitor-v2"
    except AttributeError:pass
    # Already configured by host or compatibility manifest? Prefer verified thread context.
    try:
        ctx=_fn(u,"GetThreadDpiAwarenessContext",[],C.c_void_p)()
        if _fn(u,"AreDpiAwarenessContextsEqual",[C.c_void_p,C.c_void_p],W.BOOL)(ctx,C.c_void_p(-4)):return "per-monitor-v2"
        if _fn(u,"GetAwarenessFromDpiAwarenessContext",[C.c_void_p],C.c_int)(ctx)==2:return "per-monitor"
    except AttributeError:pass
    try:
        if C.WinDLL("shcore").SetProcessDpiAwareness(2)==0:return "per-monitor"
    except (OSError,AttributeError):pass
    try:u.SetProcessDPIAware()
    except AttributeError:pass
    return "fallback"

@contextmanager
def physical_pixels():
    """Temporarily use per-monitor-aware physical coordinates on the calling thread."""
    previous=None;setter=None
    if sys.platform=="win32":
        try:
            setter=_fn(_user32(),"SetThreadDpiAwarenessContext",[C.c_void_p],C.c_void_p)
            previous=setter(C.c_void_p(-4)) or setter(C.c_void_p(-3))
        except (AttributeError,OSError):pass
    try:yield
    finally:
        if previous and setter:setter(previous)

class MONITORINFO(C.Structure):
    _fields_=[("cbSize",W.DWORD),("rcMonitor",W.RECT),("rcWork",W.RECT),("dwFlags",W.DWORD)]

@dataclass(frozen=True)
class Display:
    left:int;top:int;right:int;bottom:int;dpi:int=96
    @property
    def width(self):return self.right-self.left
    @property
    def height(self):return self.bottom-self.top

def hwnd(root):
    u=_user32()
    return _fn(u,"GetAncestor",[W.HWND,W.UINT],W.HWND)(root.winfo_id(),2) or root.winfo_id()

def monitor_info(root,point=None):
    if sys.platform=="win32":
        try:
            u=_user32()
            with physical_pixels():
                handle=hwnd(root)
                if point is None:
                    mon=_fn(u,"MonitorFromWindow",[W.HWND,W.DWORD],W.HANDLE)(handle,2)
                else:
                    mon=_fn(u,"MonitorFromPoint",[W.POINT,W.DWORD],W.HANDLE)(W.POINT(*point),2)
                info=MONITORINFO();info.cbSize=C.sizeof(info)
                if not _fn(u,"GetMonitorInfoW",[W.HANDLE,C.POINTER(MONITORINFO)],W.BOOL)(mon,C.byref(info)):raise OSError("monitor")
                dpi=96
                try:
                    # When restoring onto another monitor, query that monitor, not the current HWND.
                    if point is not None:
                        dx=W.UINT();dy=W.UINT()
                        sh=C.WinDLL("shcore")
                        if _fn(sh,"GetDpiForMonitor",[W.HANDLE,C.c_int,C.POINTER(W.UINT),C.POINTER(W.UINT)],C.c_long)(mon,0,C.byref(dx),C.byref(dy))==0:dpi=dx.value
                    else:dpi=_fn(u,"GetDpiForWindow",[W.HWND],W.UINT)(handle) or 96
                except (AttributeError,OSError):pass
                r=info.rcWork;return Display(r.left,r.top,r.right,r.bottom,max(96,min(480,int(dpi))))
        except (AttributeError,OSError,ValueError,tk.TclError):pass
    return Display(0,0,root.winfo_screenwidth(),max(100,root.winfo_screenheight()-48),round(float(root.tk.call("tk","scaling"))*72))

def ui_ratio(display, size, base):
    # Maintain readable point fonts while fitting the actual available physical workspace.
    w,h=size;bw,bh=base
    return round(max(.60,min(display.dpi/96,w/bw,h/bh)),3)

def client_limit(display):
    # Reserve a DPI-scaled native title bar and borders, independent of UI font scaling.
    return max(200,display.width-round(20*display.dpi/96)),max(160,display.height-round(54*display.dpi/96))

def fit_rect(display,rect):
    """Physical OUTER rect; clamp to work area including negative monitor origins."""
    x,y,w,h=map(int,rect)
    w=max(1,min(w,display.width));h=max(1,min(h,display.height))
    return max(display.left,min(x,display.right-w)),max(display.top,min(y,display.bottom-h)),w,h

def initial_size(display,base,saved=None):
    wmax,hmax=client_limit(display);ratio=display.dpi/96
    w,h=(round(base[0]*ratio),round(base[1]*ratio))
    if saved:
        w,h=saved[2],saved[3]
    return max(200,min(w,wmax)),max(160,min(h,hmax))

def read_bounds(path):
    try:
        v=json.loads(path.read_text(encoding="utf-8"))["bounds"]
        if len(v)==4 and all(type(n) is int and abs(n)<100000 for n in v) and v[2]>=200 and v[3]>=160:return tuple(v)
    except (OSError,ValueError,TypeError,KeyError):pass
    return None

def write_bounds(path,bounds):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps({"bounds":list(bounds)}),encoding="utf-8");os.replace(tmp,path)

def outer_rect(root):
    if sys.platform=="win32":
        try:
            r=W.RECT()
            with physical_pixels():
                if _fn(_user32(),"GetWindowRect",[W.HWND,C.POINTER(W.RECT)],W.BOOL)(hwnd(root),C.byref(r)):
                    return r.left,r.top,r.right-r.left,r.bottom-r.top
        except (OSError,AttributeError):pass
    return root.winfo_x(),root.winfo_y(),root.winfo_width(),root.winfo_height()

def place_outer(root,rect):
    x,y,w,h=rect
    if sys.platform=="win32":
        try:
            with physical_pixels():
                if _fn(_user32(),"SetWindowPos",[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT],W.BOOL)(hwnd(root),None,x,y,w,h,0x0004|0x0010):return
        except (OSError,AttributeError):pass
    # Tk negative geometry is relative to the far screen edge, so native path is preferred.
    root.geometry(f"{w}x{h}+{max(0,x)}+{max(0,y)}")

class AdaptiveDisplay:
    def __init__(self,root,kind,base,minimum):
        self.root=root;self.base=base;self.minimum=minimum;self.kind=kind
        self.path=pathlib.Path(os.environ.get("LOCALAPPDATA",str(pathlib.Path.home())))/("FishingAutoAdmin" if kind=="admin" else "FishingAuto")/"window_bounds.json"
        self.saved=read_bounds(self.path);self.timer=None;self.closed=False;self.ratio=None;self.fonts=[];self.callback=None
        # Keep an explicitly supplied Tk test scale separate from real monitor DPI.
        root.update_idletasks()
        self.display=monitor_info(root,(self.saved[0]+self.saved[2]//2,self.saved[1]+self.saved[3]//2) if self.saved else None)
        size=initial_size(self.display,base,self.saved)
        self.apply_limits(self.display)
        self.ratio=ui_ratio(self.display,size,base)
        root.tk.call("tk","scaling",self.ratio*96/72)
        root.geometry(f"{size[0]}x{size[1]}")
    def apply_limits(self,display):
        mw,mh=client_limit(display)
        self.root.minsize(min(self.minimum[0],mw),min(self.minimum[1],mh))
    def finish(self,callback=None):
        self.callback=callback
        root=self.root;root.update_idletasks()
        # Tk font sizes are normally point sizes. Use private named pixel fonts so
        # a later monitor change updates existing widgets, not just new widgets.
        style=ttk.Style(root)
        names=set([".","TLabel","TButton","TEntry","TCombobox","TCheckbutton","TNotebook.Tab","Treeview","Treeview.Heading"])
        widgets=[]
        def walk(w):
            for child in w.winfo_children():
                if isinstance(child,tk.Toplevel):continue
                widgets.append(child);walk(child)
        walk(root)
        for w in widgets:
            try:
                s=w.cget("style")
                if s:names.add(str(s))
            except tk.TclError:pass
        def register(spec,assign):
            if not spec:return
            try:
                f=tkfont.Font(root=root,font=spec)
                size=int(f.cget("size"))
                points=abs(size)*72/(96*self.ratio) if size<0 else max(1,size)
                f.configure(size=-max(1,round(points*96/72*self.ratio)))
                assign(f);self.fonts.append((f,points))
            except (tk.TclError,ValueError,TypeError):pass
        for name in names:
            spec=style.configure(name)
            if spec and spec.get("font"):register(spec["font"],lambda f,n=name:style.configure(n,font=f))
        for w in widgets:
            try:
                spec=w.cget("font")
                if spec:register(spec,lambda f,widget=w:widget.configure(font=f))
            except tk.TclError:pass
        root.update_idletasks()
        rect=outer_rect(root)
        if self.saved:
            rect=(self.saved[0],self.saved[1],rect[2],rect[3])
        elif not (self.display.left<=rect[0]<self.display.right and self.display.top<=rect[1]<self.display.bottom):
            rect=(self.display.left,self.display.top,rect[2],rect[3])
        target=fit_rect(self.display,rect)
        if target!=outer_rect(root):place_outer(root,target)
        root.bind("<Destroy>",self.cleanup,add="+")
        if self.callback:self.callback(self.ratio)
        self.schedule()
    def refresh(self,display=None,force=False):
        root=self.root
        if self.closed or root.state()=="iconic":return
        display=display or monitor_info(root)
        moved=display!=self.display
        if moved:
            self.display=display;self.apply_limits(display)
            if root.state()=="normal":
                rect=outer_rect(root);target=fit_rect(display,rect)
                if target!=rect:place_outer(root,target)
        w,h=root.winfo_width(),root.winfo_height()
        ratio=ui_ratio(display,(w,h),self.base)
        if force or abs(ratio-self.ratio)>=.025:
            self.ratio=ratio
            root.tk.call("tk","scaling",ratio*96/72)
            for f,p in self.fonts:f.configure(size=-max(1,round(p*96/72*ratio)))
            if self.callback:self.callback(ratio)
        elif moved and self.callback:self.callback(ratio)
    def schedule(self):
        if not self.closed:self.timer=self.root.after(500,self.tick)
    def tick(self):
        self.timer=None
        try:self.refresh()
        except (OSError,tk.TclError):pass
        self.schedule()
    def save(self):
        if self.root.state()!="normal":return
        try:
            x,y,_,_=outer_rect(self.root)
            write_bounds(self.path,(x,y,self.root.winfo_width(),self.root.winfo_height()))
        except OSError:pass
    def cleanup(self,event):
        if event.widget is self.root:
            self.closed=True
            if self.timer is not None:
                try:self.root.after_cancel(self.timer)
                except tk.TclError:pass
                self.timer=None
