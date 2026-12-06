"""Click-through diagnostic overlay. No input injection or game hooks.
Coordinates refer to the detector's normalized 1920x1080 frame.
"""
import ctypes as C
from ctypes import wintypes as W
import sys
import tkinter as tk

TUBE=(1220,265,1303,805)
FISH_X=1261
# Unusual exact colors allow detecting accidental capture of the overlay.
TUBE_COLOR='#12d9fa'
BAR_COLOR='#25fa64'
FISH_COLOR='#fa3265'
DEADBAND_COLOR='#f4cc28'
BG='#ff00ff'

def geometry(rect, result, deadband):
    """Return client-relative geometry; do not invent missing detections."""
    sx=rect['width']/1920; sy=rect['height']/1080
    def box(b):return tuple(round(v*(sx if i%2==0 else sy)) for i,v in enumerate(b))
    g={'tube':box(TUBE),'bar':None,'fish':None,'deadband':None}
    if result['bar'] is not None:
        top,bottom=result['bar']; mid=(top+bottom)/2
        g['bar']=box((1224,top,1298,bottom))
        g['deadband']=box((1224,max(265,mid-deadband),1298,min(805,mid+deadband)))
    if result['fish'] is not None:
        x=round(FISH_X*sx); y=round(result['fish']*sy); radius=max(4,round(10*min(sx,sy)))
        g['fish']=(x-radius,y-radius,x+radius,y+radius)
    return g

def captured_overlay(frame):
    """Detect our exact colors in the normalized ROI, before detection.
    Conservative guard, not a guarantee for every capture implementation.
    """
    import numpy as np
    a=frame[255:815,1210:1313].astype(np.int16)
    for color in (TUBE_COLOR,BAR_COLOR,FISH_COLOR,DEADBAND_COLOR):
        rgb=tuple(int(color[i:i+2],16) for i in (1,3,5))
        if np.count_nonzero(np.max(np.abs(a-np.array(rgb[::-1])),axis=2)<=3)>45:return True
    return False

class GameOverlay:
    def __init__(self, root, user32):
        self.u=user32;self.win=None;self.visible=False;self.last_rect=None
        if sys.platform!='win32' or sys.getwindowsversion().build<19041:
            raise RuntimeError('Overlay requires Windows 10 version 2004 or newer.')
        w=tk.Toplevel(root);self.win=w
        try:
            w.withdraw();w.overrideredirect(True);w.configure(bg=BG)
            w.attributes('-transparentcolor',BG);w.attributes('-topmost',True)
            self.canvas=tk.Canvas(w,bg=BG,highlightthickness=0,borderwidth=0);self.canvas.pack(fill='both',expand=True)
            w.geometry('1x1+0+0');w.update_idletasks()
            u=self.u;u.GetAncestor.argtypes=[W.HWND,W.UINT];u.GetAncestor.restype=W.HWND
            self.h=u.GetAncestor(w.winfo_id(),2) or w.winfo_id()
            # Tk's outer wrapper must exist before applying native flags.
            frame=w.wm_frame()
            if frame:self.h=int(str(frame),0)
            u.GetWindowLongW.argtypes=[W.HWND,C.c_int];u.GetWindowLongW.restype=W.LONG
            u.SetWindowLongW.argtypes=[W.HWND,C.c_int,W.LONG];u.SetWindowLongW.restype=W.LONG
            u.SetWindowPos.argtypes=[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT];u.SetWindowPos.restype=W.BOOL
            u.ShowWindow.argtypes=[W.HWND,C.c_int];u.ShowWindow.restype=W.BOOL
            u.SetWindowDisplayAffinity.argtypes=[W.HWND,W.DWORD];u.SetWindowDisplayAffinity.restype=W.BOOL
            u.GetWindowDisplayAffinity.argtypes=[W.HWND,C.POINTER(W.DWORD)];u.GetWindowDisplayAffinity.restype=W.BOOL
            style=u.GetWindowLongW(self.h,-20)
            # Layered, click-through, no activation, no taskbar button.
            wanted=0x80000|0x20|0x08000000|0x80
            u.SetWindowLongW(self.h,-20,style|wanted)
            if u.GetWindowLongW(self.h,-20)&wanted!=wanted:raise RuntimeError('Could not set click-through window styles')
            # Prevent diagnostic graphics from being fed back into our own screenshot.
            if not u.SetWindowDisplayAffinity(self.h,0x11):raise RuntimeError('Capture exclusion unavailable; use Debug View instead')
            w.deiconify();w.update_idletasks()
            u.ShowWindow(self.h,0)
            if u.GetWindowLongW(self.h,-20)&wanted!=wanted:raise RuntimeError('Click-through styles lost on mapping')
            affinity=W.DWORD()
            if not u.GetWindowDisplayAffinity(self.h,C.byref(affinity)) or affinity.value!=0x11:raise RuntimeError('Capture exclusion could not be verified')
        except Exception:
            w.destroy();self.win=None;raise
    def hide(self):
        if self.visible:
            self.u.ShowWindow(self.h,0);self.visible=False;self.last_rect=None
    def draw(self,rect,result,deadband,action,opts):
        if not opts['show_overlay'] or result['state']!='mini':self.hide();return
        g=geometry(rect,result,deadband);c=self.canvas
        c.delete('all')
        if opts['overlay_tube']:c.create_rectangle(*g['tube'],outline=TUBE_COLOR,width=2)
        if opts['overlay_bar'] and g['bar'] is not None:c.create_rectangle(*g['bar'],outline=BAR_COLOR,width=2)
        if opts['overlay_deadband'] and g['deadband'] is not None:c.create_rectangle(*g['deadband'],outline=DEADBAND_COLOR,dash=(4,3),width=1)
        if opts['overlay_fish'] and g['fish'] is not None:c.create_oval(*g['fish'],outline=FISH_COLOR,width=2)
        if opts['overlay_status']:
            x,y,_,_=g['tube']; text=f"Fish: {'OK' if g['fish'] else '--'} | Bar: {'OK' if g['bar'] else '--'} | {action}"
            c.create_text(x,y-12,text=text,anchor='sw',fill='white',font=('Segoe UI',10,'bold'))
        pos=tuple(rect[k] for k in ('left','top','width','height'))
        if not self.visible or pos!=self.last_rect:
            # SWP_NOACTIVATE | SWP_SHOWWINDOW; native positioning supports negative monitors.
            if not self.u.SetWindowPos(self.h,W.HWND(-1),*pos,0x10|0x40):raise RuntimeError('Cannot position overlay')
            self.visible=True;self.last_rect=pos
    def destroy(self):
        self.hide()
        if self.win:self.win.destroy();self.win=None
