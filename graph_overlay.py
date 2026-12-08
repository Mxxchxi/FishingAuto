"""Independent click-through desktop telemetry graph; no capture or injection."""
import tkinter as tk
import ctypes
from ctypes import wintypes
import sys

class OverlayWindow:
    def __init__(self, root, transparent=False):
        self.win=tk.Toplevel(root)
        self.visible=False
        self.last_rect=None
        self.last_draw=0.0
        self.hwnd=None
        try:
            self.win.withdraw()
            self.win.overrideredirect(True)
            self.win.attributes("-topmost",True)
            bg="#ff00ff" if transparent else "#151a2b"
            self.win.configure(bg=bg)
            if transparent:self.win.attributes("-transparentcolor",bg)
            else:self.win.attributes("-alpha",0.84)
            self.win.geometry("340x150+30+80")
            self.canvas=tk.Canvas(self.win,bg=bg,highlightthickness=0,borderwidth=0)
            self.canvas.pack(fill="both",expand=True)
            self.win.update_idletasks()
            if sys.platform=="win32":
                u=ctypes.WinDLL("user32",use_last_error=True)
                u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];u.GetAncestor.restype=wintypes.HWND
                hwnd=u.GetAncestor(self.win.winfo_id(),2)
                frame=self.win.wm_frame()
                if frame:hwnd=int(str(frame),0)
                if not hwnd:raise RuntimeError("Graph overlay window unavailable")
                u.GetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int];u.GetWindowLongW.restype=ctypes.c_long
                u.SetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int,ctypes.c_long];u.SetWindowLongW.restype=ctypes.c_long
                style=u.GetWindowLongW(hwnd,-20)
                ctypes.set_last_error(0)
                result=u.SetWindowLongW(hwnd,-20,style|0x20|0x80000|0x08000000|0x80)
                if result==0 and ctypes.get_last_error():raise ctypes.WinError(ctypes.get_last_error())
                # Normal display affinity: allow desktop screen sharing.
                u.SetWindowDisplayAffinity.argtypes=[wintypes.HWND,wintypes.DWORD];u.SetWindowDisplayAffinity.restype=wintypes.BOOL
                u.SetWindowDisplayAffinity(hwnd,0)
                u.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
                u.SetWindowPos.restype=wintypes.BOOL
                u.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int];u.ShowWindow.restype=wintypes.BOOL
                self.u=u;self.hwnd=hwnd
                self.win.deiconify();self.win.update_idletasks()
                u.ShowWindow(hwnd,0)
                if transparent:
                    u.SetLayeredWindowAttributes.argtypes=[wintypes.HWND,wintypes.DWORD,wintypes.BYTE,wintypes.DWORD]
                    u.SetLayeredWindowAttributes.restype=wintypes.BOOL
                    if not u.SetLayeredWindowAttributes(hwnd,0x00ff00ff,255,1):
                        raise ctypes.WinError(ctypes.get_last_error())
                if u.GetWindowLongW(hwnd,-20)&(0x20|0x80000|0x08000000|0x80)!=(0x20|0x80000|0x08000000|0x80):
                    raise RuntimeError("Graph click-through styles lost on mapping.")
            else: self.win.withdraw()
        except Exception:
            self.win.destroy()
            raise
    def hide(self):
        if self.visible:
            if self.hwnd:self.u.ShowWindow(self.hwnd,0)
            else:self.win.withdraw()
            self.visible=False
            self.last_rect=None
    def show_at(self,pos):
        if not self.visible or pos!=self.last_rect:
            if self.hwnd:
                if not self.u.SetWindowPos(self.hwnd,wintypes.HWND(-1),*pos,0x10|0x40):raise RuntimeError("Cannot position graph overlay")
            else:
                self.win.geometry(f"{pos[2]}x{pos[3]}{pos[0]:+d}{pos[1]:+d}");self.win.deiconify()
            self.visible=True;self.last_rect=pos
    def destroy(self):
        self.hide()
        if self.win.winfo_exists():self.win.destroy()

from session_metrics import overlay_rect

class GraphOverlay(OverlayWindow):
    def draw(self,history,now,rect=None,show_graph=True,stats=None,position="Top Left",opacity=84,colors=None):
        if rect is None or not (show_graph or stats):self.hide();return
        w=480 if show_graph and stats else 340 if show_graph else 200
        h=20 + 22 * len(stats) if stats else 150
        pos=overlay_rect(rect,w,h,position)
        self.show_at(pos)
        self.win.attributes("-alpha",max(.2,min(1,opacity/100)))
        if now-self.last_draw<.1:return
        self.last_draw=now
        g=self.canvas;g.delete("all")
        bg,fg,muted,border,fish,bar=colors or ("#151a2b","#e8e9f4","#a6acc6","#41465a","#fda4af","#86efac")
        g.configure(bg=bg)
        w,h=pos[2:]
        split=int(w*.60) if show_graph and stats else w if show_graph else 0
        if show_graph:
            g.create_text(8,8,anchor="nw",text="POSITION / LAST 5s",fill=fg)
            for j in range(5):
                y=30+j*(h-48)/4
                g.create_line(8,y,split-8,y,fill=border)
            for idx,color in ((1,fish),(2,bar)):
                prev=None
                for p in history:
                    if p[idx] is None:prev=None;continue
                    x=8+(split-16)*max(0,min(1,1-(now-p[0])/5))
                    y=30+(h-48)*max(0,min(1,(p[idx]-265)/540))
                    if prev:g.create_line(*prev,x,y,fill=color,width=2)
                    prev=(x,y)
            g.create_text(8,h-5,anchor="sw",text="Fish Y",fill=fish)
            g.create_text(split-8,h-5,anchor="se",text="Bar Y",fill=bar)
        if stats:
            if split:g.create_line(split,8,split,h-8,fill=border)
            for i,(name,value) in enumerate(zip(("Caught","Lost","Unknown","Win rate","Runtime","AVG TIME","FISH / HOUR","Next Refill"),stats)):
                y=10+i*(h-20)/len(stats)
                g.create_text(split+8,y,anchor="nw",text=name,fill=muted)
                g.create_text(w-8,y,anchor="ne",text=value,fill=fg)
