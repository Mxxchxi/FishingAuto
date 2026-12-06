"""Independent click-through desktop telemetry graph; no capture or injection."""
import tkinter as tk
import ctypes
from ctypes import wintypes
import sys

class GraphOverlay:
    def __init__(self, root):
        self.win=tk.Toplevel(root)
        try:
            self.win.withdraw()
            self.win.overrideredirect(True)
            self.win.attributes("-topmost",True)
            self.win.attributes("-alpha",0.84)
            self.win.geometry("340x150+30+80")
            self.canvas=tk.Canvas(self.win,bg="#151a2b",highlightthickness=0)
            self.canvas.pack(fill="both",expand=True)
            self.win.update_idletasks()
            if sys.platform=="win32":
                u=ctypes.WinDLL("user32",use_last_error=True)
                u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];u.GetAncestor.restype=wintypes.HWND
                hwnd=u.GetAncestor(self.win.winfo_id(),2)
                if not hwnd:raise RuntimeError("Graph overlay window unavailable")
                u.GetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int];u.GetWindowLongW.restype=ctypes.c_long
                u.SetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int,ctypes.c_long];u.SetWindowLongW.restype=ctypes.c_long
                style=u.GetWindowLongW(hwnd,-20)
                ctypes.set_last_error(0)
                result=u.SetWindowLongW(hwnd,-20,style|0x20|0x80000|0x08000000|0x80)
                if result==0 and ctypes.get_last_error():raise ctypes.WinError(ctypes.get_last_error())
                # Exclude overlay from supported Windows screen-capture APIs.
                u.SetWindowDisplayAffinity.argtypes=[wintypes.HWND,wintypes.DWORD];u.SetWindowDisplayAffinity.restype=wintypes.BOOL
                if not u.SetWindowDisplayAffinity(hwnd,0x11):
                    raise RuntimeError("Windows could not exclude the graph from screen capture.")
                u.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int]
                u.ShowWindow(hwnd,4)
            else: self.win.deiconify()
        except Exception:
            self.win.destroy()
            raise
    def draw(self,history,now):
        g=self.canvas;g.delete("all")
        w=max(g.winfo_width(),340);h=max(g.winfo_height(),150)
        g.create_text(8,8,anchor="nw",text="POSITION / LAST 5s",fill="#e8e9f4")
        g.create_text(w-8,8,anchor="ne",text="Fish / Bar",fill="#a6acc6")
        for j in range(5):
            y=30+j*(h-48)/4
            g.create_line(8,y,w-8,y,fill="#30354a")
        for idx,color in ((1,"#fda4af"),(2,"#86efac")):
            prev=None
            for p in history:
                if p[idx] is None:prev=None;continue
                x=8+(w-16)*max(0,min(1,1-(now-p[0])/5))
                y=30+(h-48)*max(0,min(1,(p[idx]-265)/540))
                if prev:g.create_line(*prev,x,y,fill=color,width=2)
                prev=(x,y)
        g.create_text(8,h-5,anchor="sw",text="Fish Y",fill="#fda4af")
        g.create_text(w-8,h-5,anchor="se",text="Bar center Y",fill="#86efac")
    def destroy(self):
        if self.win.winfo_exists():self.win.destroy()
