"""Game diagnostics using the same native window lifecycle as GraphOverlay."""
from graph_overlay import OverlayWindow
from overlay import geometry, TUBE_COLOR, BAR_COLOR, FISH_COLOR, DEADBAND_COLOR

class UnifiedGameOverlay(OverlayWindow):
    def __init__(self,root,user32):
        super().__init__(root,transparent=True)

    def draw(self,rect,result,deadband,action,opts):
        if not opts["show_overlay"] or result["state"]!="mini":
            self.hide();return
        g=geometry(rect,result,deadband)
        c=self.canvas;c.delete("all")
        if opts["overlay_tube"]:c.create_rectangle(*g["tube"],outline=TUBE_COLOR,width=2)
        if opts["overlay_bar"] and g["bar"] is not None:c.create_rectangle(*g["bar"],outline=BAR_COLOR,width=2)
        if opts["overlay_deadband"] and g["deadband"] is not None:c.create_rectangle(*g["deadband"],outline=DEADBAND_COLOR,dash=(4,3),width=1)
        if opts["overlay_fish"] and g["fish"] is not None:c.create_oval(*g["fish"],outline=FISH_COLOR,width=2)
        if opts["overlay_status"]:
            x,y,_,_=g["tube"]
            c.create_text(x,y-12,text=f"Fish: {'OK' if g['fish'] else '--'} | Bar: {'OK' if g['bar'] else '--'} | {action}",anchor="sw",fill="white",font=("Segoe UI",10,"bold"))
        self.show_at(tuple(int(rect[k]) for k in ("left","top","width","height")))
        return len(c.find_all())
