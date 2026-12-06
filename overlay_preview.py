"""Responsive 16:9 debug preview, with an interactive simulation while stopped."""
import tkinter as tk
from PIL import Image, ImageTk
from session_metrics import overlay_rect

def fit_16_9(width,height):
    w=min(max(1,width),max(1,round(height*16/9)))
    h=min(max(1,height),max(1,round(w*9/16)))
    return (width-w)//2,(height-h)//2,w,h

class OverlayPreview(tk.Canvas):
    def __init__(self,parent,app,mode):
        super().__init__(parent,bg="#0b0e18",highlightthickness=0,height=180,width=320)
        self.app=app;self.mode=mode;self.frame=None;self.photo=None;self.viewport=None
        self.bind("<Configure>",lambda e:self.redraw())
        self.bind("<Map>",lambda e:self.redraw())
        for v in [app.vars[k] for k in ("show_overlay","overlay_tube","overlay_bar","overlay_fish","overlay_deadband","overlay_status")]+[app.display_graph,app.display_statistics,app.overlay_position,app.overlay_opacity]:
            v.trace_add("write",lambda *_:self.redraw())
    def set_frame(self,frame):
        if frame is None and self.frame is None:return
        self.frame=frame
        self.mode.set("LIVE DEBUG FRAME" if frame is not None else "SIMULATION / 1920 × 1080")
        self.redraw()
    def redraw(self):
        width,height=self.winfo_width(),self.winfo_height()
        if width<8 or height<8:return
        self.delete("all");x,y,w,h=fit_16_9(width,height);self.viewport=(x,y,w,h)
        if self.frame is not None:
            self.photo=ImageTk.PhotoImage(self.frame.resize((w,h),Image.Resampling.BILINEAR),master=self)
            self.create_image(x,y,anchor="nw",image=self.photo,tags=("live",))
            return
        self.photo=None
        sx=w/1920;sy=h/1080
        def coords(a,b,c,d):return x+a*sx,y+b*sy,x+c*sx,y+d*sy
        def rect(a,b,c,d,**kw):return self.create_rectangle(*coords(a,b,c,d),**kw)
        def line(a,b,c,d,**kw):return self.create_line(*coords(a,b,c,d),**kw)
        def label(a,b,text,fill="#e8e9f4",anchor="nw",size=8,**kw):
            return self.create_text(x+a*sx,y+b*sy,text=text,fill=fill,anchor=anchor,font=("Segoe UI",max(4,round(size*w/600))),**kw)
        rect(0,0,1920,1080,fill="#111827",outline="#41465a",tags=("viewport",))
        for a in range(0,1921,240):line(a,0,a,1080,fill="#1d2535")
        for b in range(0,1081,180):line(0,b,1920,b,fill="#1d2535")
        app=self.app;enabled=lambda k:app.vars[k].get()
        if enabled("show_overlay"):
            if enabled("overlay_tube"):rect(1220,265,1303,805,outline="#12d9fa",fill="#152635",width=2,tags=("tube",))
            if enabled("overlay_bar"):rect(1224,430,1298,530,outline="#25fa64",fill="#26584d",width=2,tags=("bar",))
            if enabled("overlay_fish"):line(1310,480,1335,480,fill="#fa3265",width=3,tags=("fish",))
            if enabled("overlay_deadband"):
                for b in (475,485):line(1200,b,1218,b,fill="#f4cc28",width=2,tags=("deadband",))
            if enabled("overlay_status"):label(1261,240,"Fish OK | Bar OK | MINI",anchor="s",size=7,tags=("status",))
        graph,stats=app.display_graph.get(),app.display_statistics.get()
        if not (graph or stats):return
        ow=480 if graph and stats else 340 if graph else 200;oh=180 if stats else 150
        a,b,ow,oh=overlay_rect(dict(left=0,top=0,width=1920,height=1080),ow,oh,app.overlay_position.get())
        alpha=app.overlay_opacity.get()/100
        def blend(color):
            base="#111827"
            return "#"+"".join(f"{round(int(base[i:i+2],16)*(1-alpha)+int(color[i:i+2],16)*alpha):02x}" for i in (1,3,5))
        rect(a,b,a+ow,b+oh,fill=blend("#151a2b"),outline=blend("#69708a"),tags=("telemetry",))
        split=int(ow*.60) if graph and stats else ow if graph else 0
        if graph:
            label(a+8,b+6,"POSITION / LAST 5s",blend("#e8e9f4"),size=6,tags=("graph",))
            for j in range(4):line(a+8,b+35+j*28,a+split-8,b+35+j*28,fill=blend("#41465a"))
            for points,color in (([95,65,40,75,100,45,35,80],"#fda4af"),([110,85,65,55,85,75,50,65],"#86efac")):
                for i in range(len(points)-1):
                    line(a+8+i*(split-16)/7,b+20+points[i],a+8+(i+1)*(split-16)/7,b+20+points[i+1],fill=blend(color),tags=("graph",))
        if stats:
            if split:line(a+split,b+6,a+split,b+oh-6,fill=blend("#41465a"))
            for i,(name,value) in enumerate(zip(("Caught","Lost","Unknown","Win Rate","Runtime","Avg Time","Fish / Hour"),("31","0","5","100%","11:21","21.97s","163.9"))):
                label(a+split+5,b+5+i*24,name,blend("#a6acc6"),size=5,tags=("statistics",))
                label(a+ow-5,b+5+i*24,value,blend("#e8e9f4"),anchor="ne",size=5,tags=("statistics",))
