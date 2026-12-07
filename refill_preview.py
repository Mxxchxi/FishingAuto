"""Read-only file preview: no keyboard/mouse or live capture imports."""
from pathlib import Path
import cv2
import numpy as np
from bait_refill import RefillVision

def analyze_image(path,crop_known_window=False):
    p=Path(path)
    if p.stat().st_size>32*1024*1024:raise ValueError("Choose an image smaller than 32 MB")
    frame=cv2.imdecode(np.frombuffer(p.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
    if frame is None or frame.size==0:raise ValueError("Cannot decode image")
    if crop_known_window:
        if frame.shape[:2]!=(1112,1922):raise ValueError("Known window crop requires 1922x1112 image")
        frame=frame[31:1111,1:1921].copy()
    h,w=frame.shape[:2]
    if w<640 or h<360 or abs(w/h-16/9)>.09:raise ValueError("Choose a 16:9 game-client screenshot (not the full desktop)")
    v=RefillVision();hits=v.scan(frame)
    return frame,v,hits

def annotated_preview(frame,vision,hits):
    out=cv2.resize(frame,(960,540))
    for name in ("inventory","storage","bait","take","modal_bait","max","confirm","maxed"):
        d=vision.last_scores[name]
        if name not in ("inventory","storage","bait") and name not in hits:continue
        x,y,x2,y2=d["roi"];color=(65,210,90) if name in hits else (55,100,235)
        cv2.rectangle(out,(x,y),(x2-1,y2-1),color,1)
        if name in hits:
            px,py=d["point"];w,h=d["size"]
            cv2.rectangle(out,(px-w//2,py-h//2),(px-w//2+w,py-h//2+h),color,2)
            cv2.circle(out,(px,py),3,color,-1)
        text=f"{name} {d['score']} / {d['threshold']}"
        cv2.putText(out,text,(x,max(12,y-3)),cv2.FONT_HERSHEY_SIMPLEX,.39,color,1,cv2.LINE_AA)
    cv2.rectangle(out,(0,0),(960,24),(16,20,30),-1)
    cv2.putText(out,"OFFLINE | profile: "+vision.profile,(8,17),cv2.FONT_HERSHEY_SIMPLEX,.5,(240,240,240),1,cv2.LINE_AA)
    return out

def open_preview(parent):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    from PIL import Image,ImageTk
    path=filedialog.askopenfilename(parent=parent,title="Open game client screenshot",filetypes=[("Images","*.png *.jpg *.jpeg *.webp *.bmp"),("All files","*.*")])
    if not path:return
    try:
        # Explicit crop choice only for the exact uploaded window geometry.
        frame,v,hits=analyze_image(path)
        if frame.shape[:2]==(1112,1922) and messagebox.askyesno("Window border","Remove the known 1px side/bottom border and 31px title bar (1922x1112 -> 1920x1080)?",parent=parent):
            frame,v,hits=analyze_image(path,True)
        window=tk.Toplevel(parent);window.title("Offline Detection Preview — read only")
        image=Image.fromarray(cv2.cvtColor(annotated_preview(frame,v,hits),cv2.COLOR_BGR2RGB))
        image.thumbnail((max(320,min(960,parent.winfo_screenwidth()-100)),max(180,min(540,parent.winfo_screenheight()-290))))
        photo=ImageTk.PhotoImage(image,master=window)
        label=ttk.Label(window,image=photo);label.image=photo;label.pack(padx=8,pady=8)
        status=ttk.Label(window,text=f"Client {frame.shape[1]}x{frame.shape[0]} | profile {v.profile} | no game input",wraplength=600);status.pack(anchor="w",padx=8)
        box=tk.Text(window,height=9,width=56,wrap="word")
        for name,d in v.last_scores.items():
            box.insert("end",f"{name}: {d['score']} / {d['threshold']} {'PASS' if name in hits else 'MISS'} @ {d['point']}\n")
        box.configure(state="disabled");box.pack(fill="both",expand=True,padx=8,pady=8)
        ttk.Button(window,text="Close",command=window.destroy).pack(pady=(0,8))
    except Exception as exc:messagebox.showerror("Offline Preview",str(exc),parent=parent)
