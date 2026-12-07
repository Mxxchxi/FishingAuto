"""Responsive UI surfaces; independent of game capture coordinates."""
import tkinter as tk
from tkinter import ttk

def grid_flow(parent,widgets,columns,padx=3,pady=3):
    for i in range(len(widgets)):
        parent.columnconfigure(i,weight=0,minsize=0,uniform="")
        parent.rowconfigure(i,weight=0,minsize=0)
    for i in range(columns):parent.columnconfigure(i,weight=1,uniform="flow")
    for i,w in enumerate(widgets):w.grid(row=i//columns,column=i%columns,sticky="nsew",padx=padx,pady=pady)

def columns_for(width,widgets,maximum,pad=12):
    widest=max([w.winfo_reqwidth() for w in widgets]+[1])+pad
    return max(1,min(maximum,width//widest))

def reveal(canvas,widget):
    canvas.update_idletasks()
    if not widget.winfo_ismapped():return
    b=canvas.bbox("all")
    if not b:return
    for pos,size,move,origin,total,available in (
        (widget.winfo_rootx()-canvas.winfo_rootx(),widget.winfo_width(),canvas.xview_moveto,canvas.canvasx(0),b[2]-b[0],canvas.winfo_width()),
        (widget.winfo_rooty()-canvas.winfo_rooty(),widget.winfo_height(),canvas.yview_moveto,canvas.canvasy(0),b[3]-b[1],canvas.winfo_height())):
        if total>0 and (pos<0 or pos+size>available):
            target=origin+pos if pos<0 or size>available else origin+pos+size-available
            move(max(0,target/total))
    canvas.update_idletasks()

class ScrollSurface(ttk.Frame):
    def __init__(self,parent,bg="#10131f"):
        super().__init__(parent)
        self.columnconfigure(0,weight=1);self.rowconfigure(0,weight=1)
        self.canvas=tk.Canvas(self,bg=bg,highlightthickness=0,borderwidth=0)
        self.canvas.grid(row=0,column=0,sticky="nsew")
        self.v=ttk.Scrollbar(self,orient="vertical",command=self.canvas.yview)
        self.h=ttk.Scrollbar(self,orient="horizontal",command=self.canvas.xview)
        self.v.grid(row=0,column=1,sticky="ns");self.h.grid(row=1,column=0,sticky="ew")
        self.canvas.configure(yscrollcommand=self.v.set,xscrollcommand=self.h.set)
        self.body=ttk.Frame(self.canvas)
        self.item=self.canvas.create_window(0,0,window=self.body,anchor="nw")
        self.callback=None;self.last_width=None;self.pending=None
        self.canvas.bind("<Configure>",self.queue,add="+");self.body.bind("<Configure>",self.queue,add="+")
        self.bind("<Destroy>",self.cleanup,add="+")
    def queue(self,event=None):
        if self.pending is None:self.pending=self.after_idle(self.reflow)
    def cleanup(self,event):
        if event.widget is self and self.pending is not None:
            try:self.after_cancel(self.pending)
            except tk.TclError:pass
            self.pending=None
    def reflow(self):
        self.pending=None
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        if w<2 or h<2:return
        if self.callback and w!=self.last_width:
            self.last_width=w;self.callback(w,h)
            # Re-measure after Tk finishes the new grid geometry.
            self.queue();return
        width=max(w,self.body.winfo_reqwidth());height=max(h,self.body.winfo_reqheight())
        self.canvas.itemconfigure(self.item,width=width,height=height)
        self.canvas.configure(scrollregion=(0,0,width,height))
        self.v.state(["!disabled"] if height>h else ["disabled"])
        self.h.state(["!disabled"] if width>w else ["disabled"])
        if height<=h:self.canvas.yview_moveto(0)
        if width<=w:self.canvas.xview_moveto(0)
    def bind_children(self):
        def walk(w):
            if not isinstance(w,(ttk.Entry,ttk.Combobox,ttk.Scale,ttk.Treeview,tk.Text,ttk.Scrollbar)):
                w.bind("<MouseWheel>",self.wheel,add="+")
            if isinstance(w,(ttk.Button,ttk.Entry,ttk.Checkbutton,ttk.Combobox,ttk.Scale,tk.Radiobutton)):
                w.bind("<FocusIn>",lambda e:reveal(self.canvas,e.widget),add="+")
            for c in w.winfo_children():walk(c)
        walk(self.body);self.canvas.bind("<MouseWheel>",self.wheel,add="+")
    def wheel(self,event):
        if self.canvas.yview()!=(0.0,1.0):
            self.canvas.yview_scroll(-int(event.delta/120),"units");return "break"
