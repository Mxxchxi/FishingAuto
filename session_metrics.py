"""Shared session metric formatting for dashboard and overlay."""
def format_metrics(s,f,u,t):
    return (str(s),str(f),str(u),f"{100*s/(s+f):.1f}%" if s+f else "--",
            f"{t//3600:02}:{t//60%60:02}:{t%60:02}",
            f"{t/s:.2f}s" if s and t else "--",f"{3600*s/t:.1f}" if t else "--")

def overlay_rect(rect,w,h,position):
    margin=8
    width,height=rect["width"],rect["height"]
    w=min(w,max(1,width-2*margin));h=min(h,max(1,height-2*margin))
    x=rect["left"]+(width-w-margin if position.endswith("Right") else margin)
    y=rect["top"]+(height-h-margin if position.startswith("Bottom") else margin)
    return x,y,w,h
