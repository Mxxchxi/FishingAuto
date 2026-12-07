"""Native ttk toggle presentation and engine status classification."""
from PIL import Image, ImageDraw, ImageFont, ImageTk
STATE_COLORS={"STOPPED":"#94a3b8","STARTING":"#a78bfa","RUNNING":"#4ade80","WAITING":"#facc15","ERROR":"#f87171"}

def engine_state(starting,alive,stopping,has_sample,status):
    if str(status).startswith("ERROR:"):return "ERROR",str(status)
    if starting:return "STARTING","Initializing engine"
    if not alive:return "STOPPED","Engine stopped - ready to start"
    if stopping:return "WAITING","Stopping engine"
    if has_sample:return "RUNNING",str(status) if status not in ("STARTING","STOPPED") else "Engine active - game focused"
    detail=str(status)
    if not (detail.startswith("Window not found") or detail.startswith("Game not focused") or detail.startswith("Unsupported client")):
        detail="Engine active - waiting for game"
    return "WAITING",detail

def install_toggle_style(root,style,existing=None,palette=None):
    def mapped(c):return (palette or {}).get(c,c)
    # Keep the native Checkbutton command, variable, focus and keyboard behavior.
    # Only replace its indicator element with a rounded switch and ON/OFF text.
    images={}
    scale=max(.60,float(root.tk.call("tk","scaling"))/1.3333)
    w,h=round(76*scale),round(24*scale)
    for key,on,disabled in (("off",False,False),("on",True,False),("disabled_off",False,True),("disabled_on",True,True)):
        im=Image.new("RGBA",(w*2,h*2),(0,0,0,0));d=ImageDraw.Draw(im)
        def u(n):return round(n*scale*2)
        track="#292d3c" if disabled else "#7954ce" if on else "#41465a"
        knob="#62687c" if disabled else "#ffffff" if on else "#a6acc6"
        d.rounded_rectangle((u(32),u(2),u(75),u(22)),radius=u(10),fill=mapped(track))
        cx=65 if on else 42
        d.ellipse((u(cx-8),u(4),u(cx+8),u(20)),fill=mapped(knob))
        try:font=ImageFont.truetype("segoeui.ttf",u(9))
        except OSError:font=ImageFont.load_default()
        d.text((u(1),u(6)),"ON" if on else "OFF",font=font,fill=mapped("#72788e" if disabled else "#c4b5fd" if on else "#a6acc6"))
        images[key]=ImageTk.PhotoImage(im.resize((w,h),Image.Resampling.LANCZOS),master=root)
    if existing is not None:
        for key,photo in images.items():
            root.tk.call(str(existing[key]),"configure","-width",w,"-height",h)
            root.tk.call(str(existing[key]),"copy",str(photo))
        return existing
    style.element_create("Fishing.Toggle","image",images["off"],("disabled","selected",images["disabled_on"]),("disabled",images["disabled_off"]),("selected",images["on"]),sticky="e")
    style.layout("Toggle.TCheckbutton",[("Checkbutton.padding",{"sticky":"nswe","children":[("Fishing.Toggle",{"side":"right","sticky":"e"}),("Checkbutton.focus",{"side":"left","sticky":"we","children":[("Checkbutton.label",{"sticky":"w"})]})]})])
    style.configure("Toggle.TCheckbutton",background="#191d2d",foreground="#e8e9f4",padding=(8,4),focuscolor="#7954ce")
    style.map("Toggle.TCheckbutton",background=[("active","#282b43")],foreground=[("disabled","#72788e")])
    return images
