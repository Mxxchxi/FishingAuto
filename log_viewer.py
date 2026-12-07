import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
from app_logging import LEVELS,SOURCES,format_record
COLORS={"DEBUG":"#94a3b8","INFO":"#cbd5e1","SUCCESS":"#4ade80","WARNING":"#facc15","ERROR":"#f87171","CRITICAL":"#fb7185"}
class LogViewer(ttk.Frame):
    def __init__(self,parent,store):
        super().__init__(parent);self.store=store;self.last_revision=-1;self.filtered=[]
        self.search=tk.StringVar();self.level=tk.StringVar(value="All");self.source=tk.StringVar(value="All");self.follow=tk.BooleanVar(value=True)
        self.count=tk.StringVar(value="0 records")
        top=ttk.Frame(self);top.pack(fill="x")
        ttk.Label(top,text="Search Log").grid(row=0,column=0,sticky="w");ttk.Entry(top,textvariable=self.search,width=16).grid(row=0,column=1,sticky="ew")
        ttk.Label(top,text="Level").grid(row=1,column=0,sticky="w");ttk.Combobox(top,textvariable=self.level,values=("All",)+LEVELS,state="readonly",width=13).grid(row=1,column=1,sticky="ew")
        ttk.Label(top,text="Source").grid(row=1,column=2,sticky="w");ttk.Combobox(top,textvariable=self.source,values=("All",)+SOURCES,state="readonly",width=15).grid(row=1,column=3,sticky="ew")
        ttk.Checkbutton(top,text="Auto Scroll",variable=self.follow).grid(row=0,column=2,columnspan=2,sticky="w");top.columnconfigure(1,weight=1);top.columnconfigure(3,weight=1)
        buttons=ttk.Frame(self);buttons.pack(fill="x",pady=4)
        for i,(label,fn) in enumerate((("Copy Selected",self.copy_selected),("Copy All",self.copy_all),("Export Log",self.export),("Clear Log",self.clear))):
            ttk.Button(buttons,text=label,command=fn).grid(row=i//2,column=i%2,sticky="ew",padx=2,pady=1)
            buttons.columnconfigure(i%2,weight=1)
        ttk.Label(self,textvariable=self.count).pack(anchor="w")
        body=ttk.Frame(self);body.pack(fill="both",expand=True)
        self.text=tk.Text(body,bg="#151a2b",fg="#e8e9f4",wrap="word",height=10,state="disabled",undo=False)
        bar=ttk.Scrollbar(body,command=self.text.yview);bar.pack(side="right",fill="y");self.text.pack(side="left",fill="both",expand=True);self.text.configure(yscrollcommand=bar.set)
        for k,v in COLORS.items():self.text.tag_configure(k,foreground=v)
        for var in (self.search,self.level,self.source):var.trace_add("write",lambda *_:self.refresh(True))
        self.timer=self.after(250,self.tick);self.bind("<Destroy>",self.cleanup,add="+")
    def tick(self):
        self.refresh();self.timer=self.after(250,self.tick)
    def cleanup(self,event):
        if event.widget is self:
            try:self.after_cancel(self.timer)
            except tk.TclError:pass
    def refresh(self,force=False):
        rev,rows,w,e=self.store.snapshot()
        if not force and rev==self.last_revision:return
        self.last_revision=rev;q=self.search.get().casefold();l=self.level.get();s=self.source.get()
        self.filtered=[r for r in rows if (l=="All" or r[1]==l) and (s=="All" or r[2]==s) and q in format_record(r).casefold()]
        self.count.set(f"{len(self.filtered)} / {len(rows)} records | WARNING {w} | ERROR {e}")
        y=self.text.yview()[0];self.text.configure(state="normal");self.text.delete("1.0","end")
        for r in self.filtered:
            tr=getattr(self,"translate",str)
            self.text.insert("end",format_record((r[0],r[1],r[2],tr(r[3])))+"\n",r[1])
        self.text.configure(state="disabled")
        if self.follow.get():self.text.see("end")
        else:self.text.yview_moveto(y)
    def copy_selected(self):
        try:s=self.text.get("sel.first","sel.last")
        except tk.TclError:return
        self.clipboard_clear();self.clipboard_append(s)
    def copy_all(self):
        self.clipboard_clear();self.clipboard_append("\n".join(map(format_record,self.store.snapshot()[1])))
    def export(self):
        path=filedialog.asksaveasfilename(parent=self,defaultextension=".log",filetypes=[("Log","*.log"),("Text","*.txt")])
        if path:
            try:Path(path).write_text("\n".join(map(format_record,self.filtered)),encoding="utf-8")
            except OSError as e:messagebox.showerror("Export Log",str(e),parent=self)
    def clear(self):
        if messagebox.askyesno("Clear Log","Clear the visible session? Disk history is retained.",parent=self):self.store.clear();self.refresh(True)
