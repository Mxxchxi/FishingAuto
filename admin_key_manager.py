import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
import urllib.request,json,secrets,hashlib,urllib.error
BASE="https://aicwnkqgluvaxjijczfs.supabase.co"
PUB="sb_publishable_6MuQEjRIkcxMgkBsYGtoQA_osaTxWxn"
password=""
def api(action,**fields):
    req=urllib.request.Request(BASE+"/functions/v1/license-admin",data=json.dumps(dict(action=action,password=password,**fields)).encode(),headers={"Content-Type":"application/json","apikey":PUB},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=25) as r: result=json.load(r)
    except urllib.error.HTTPError as e: raise RuntimeError("Request failed: HTTP "+str(e.code))
    if not result.get("ok"):raise RuntimeError(result.get("code","DENIED"))
    return result
root=tk.Tk();root.title("FishingAuto Admin Key Manager");root.geometry("880x540")
root.withdraw()
password=simpledialog.askstring("Admin login","Admin Key",show="*",parent=root)
if not password:root.destroy();raise SystemExit
try:api("login")
except Exception as e:messagebox.showerror("Login failed",str(e));root.destroy();raise SystemExit
root.deiconify()
frame=ttk.Frame(root,padding=12);frame.pack(fill="both",expand=True)
ttk.Label(frame,text="FishingAuto / License Manager",font=("Segoe UI",18,"bold")).pack(anchor="w")
bar=ttk.Frame(frame);bar.pack(fill="x",pady=10)
days=tk.StringVar(value="30");note=tk.StringVar()
ttk.Label(bar,text="Days or lifetime").pack(side="left");ttk.Entry(bar,textvariable=days,width=12).pack(side="left",padx=5)
ttk.Label(bar,text="Note").pack(side="left");ttk.Entry(bar,textvariable=note,width=24).pack(side="left",padx=5)
tree=ttk.Treeview(frame,columns=("note","state","days","expiry","device"),show="headings",selectmode="browse")
for c,w in zip(("note","state","days","expiry","device"),(180,100,80,210,160)):tree.heading(c,text=c.title());tree.column(c,width=w)
tree.pack(fill="both",expand=True)
def refresh():
    try:
        rows=api("list")["rows"]
        tree.delete(*tree.get_children())
        for x in rows:tree.insert("","end",iid=x["id"],values=(x["note"],"Revoked" if x["revoked"] else ("Bound" if x["hwid_hash"] else "Unused"),x["duration_days"] or "Lifetime",x["expires_at"] or "-",x["hwid_hash"][:12] if x["hwid_hash"] else "-"))
    except Exception as e:messagebox.showerror("Error",str(e))
def create():
    try:
        d=None if days.get().strip().lower()=="lifetime" else int(days.get())
        if d is not None and not 1<=d<=36500:raise ValueError("Invalid days")
        key=api("create",days=d,note=note.get())["key"]
        root.clipboard_clear();root.clipboard_append(key);root.update()
        messagebox.showinfo("Created / copied",key+"\nSave this key now; only its hash is stored online.")
        refresh()
    except Exception as e:messagebox.showerror("Error",str(e))
def modify(body):
    sel=tree.selection()
    if not sel:return
    if not messagebox.askyesno("Confirm","Apply change to selected license?"):return
    try:api("reset" if "hwid_hash" in body else ("revoke" if body["revoked"] else "enable"),id=sel[0]);refresh()
    except Exception as e:messagebox.showerror("Error",str(e))
ttk.Button(bar,text="Generate & Copy",command=create).pack(side="left")
actions=ttk.Frame(frame);actions.pack(fill="x",pady=8)
for name,fn in [("Refresh",refresh),("Reset HWID",lambda:modify({"hwid_hash":None})),("Revoke",lambda:modify({"revoked":True})),("Enable",lambda:modify({"revoked":False}))]:ttk.Button(actions,text=name,command=fn).pack(side="left",padx=4)
refresh();root.mainloop()
