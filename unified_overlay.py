"""Compact graph-style diagnostic windows, with the original capture guard retained."""
from graph_overlay import OverlayWindow
from overlay import geometry, TUBE_COLOR, BAR_COLOR, FISH_COLOR, DEADBAND_COLOR

class UnifiedGameOverlay:
    def __init__(self,root,user32):
        self.root=root
        self.windows={}
    def hide(self):
        for w in self.windows.values():w.hide()
    def destroy(self):
        for w in self.windows.values():w.destroy()
        self.windows.clear()
    def draw(self,rect,result,deadband,action,opts):
        if not opts["show_overlay"] or result["state"]!="mini":
            self.hide();return 0
        g=geometry(rect,result,deadband)
        active=set()
        def panel(key,x,y,w,h,color,label=None):
            w=max(3,int(w));h=max(3,int(h))
            pos=(int(rect["left"]+x),int(rect["top"]+y),w,h)
            if key not in self.windows:self.windows[key]=OverlayWindow(self.root,transparent=False)
            win=self.windows[key]
            win.canvas.delete("all")
            if label:win.canvas.create_text(5,h/2,anchor="w",text=label,fill=color,font=("Segoe UI",10,"bold"))
            else:win.canvas.create_rectangle(0,0,w,h,fill=color,outline=color)
            win.show_at(pos)
            active.add(key)
        def outline(key,box,color):
            x,y,r,b=box
            panel(key+"_l",x-3,y,3,b-y,color)
            panel(key+"_r",r,y,3,b-y,color)
            panel(key+"_t",x,y-3,r-x,3,color)
            panel(key+"_b",x,b,r-x,3,color)
        try:
            if opts["overlay_tube"]:outline("tube",g["tube"],TUBE_COLOR)
            if opts["overlay_bar"] and g["bar"] is not None:outline("bar",g["bar"],BAR_COLOR)
            if opts["overlay_deadband"] and g["deadband"] is not None:
                x,y,r,b=g["deadband"]
                panel("deadband_t",x-10,y,8,3,DEADBAND_COLOR)
                panel("deadband_b",x-10,b,8,3,DEADBAND_COLOR)
            if opts["overlay_fish"] and g["fish"] is not None:
                x,y,r,b=g["fish"]
                panel("fish",r+4,(y+b)/2-3,12,6,FISH_COLOR)
            if opts["overlay_status"]:
                x,y,_,_=g["tube"]
                panel("status",max(0,x-100),max(0,y-30),250,24,"white",f"Fish: {'OK' if g['fish'] else '--'} | Bar: {'OK' if g['bar'] else '--'} | {action}")
            for key,win in self.windows.items():
                if key not in active:win.hide()
            return len(active)
        except Exception:
            self.hide()
            raise
