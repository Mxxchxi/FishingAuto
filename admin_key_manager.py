import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
import urllib.request,json,secrets,hashlib,urllib.error
BASE="https://aicwnkqgluvaxjijczfs.supabase.co"
PUB="sb_publishable_6MuQEjRIkcxMgkBsYGtoQA_osaTxWxn"
token=""
def request(path,method="GET",body=None,auth=True):
    h={"apikey":PUB,"Content-Type":"application/json","Prefer":"return=representation"}
    if auth:h["Authorization"]="Bearer "+token
    req=urllib.request.Request(BASE+path,data=None if body is None else json.dumps(body).encode(),headers=h,method=method)
    try:
        with urllib.request.urlopen(req,timeout=15) as r:
            raw=r.read();return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:raise RuntimeError("Request failed: HTTP "+str(e.code))
root=tk.Tk();root.title("FishingAuto Admin Key Manager");root.geometry("880x540")
root.withdraw()
email=simpledialog.askstring("Admin login","Supabase Auth email",parent=root)
password=simpledialog.askstring("Admin login","Password",show="*",parent=root) if email else None
if not password:root.destroy();raise SystemExit
try:
    token=request("/auth/v1/token?grant_type=password","POST",{"email":email,"password":password},False)["access_token"]
    if not request("/rest/v1/fa_admins?select=user_id"):raise RuntimeError("Account is not authorized as admin")
except Exception as e:messagebox.showerror("Login failed",str(e));root.destroy();raise SystemExit
del password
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
        rows=request("/rest/v1/fa_licenses?select=id,note,revoked,duration_days,expires_at,hwid_hash&order=created_at.desc")
        tree.delete(*tree.get_children())
        for x in rows:tree.insert("","end",iid=x["id"],values=(x["note"],"Revoked" if x["revoked"] else ("Bound" if x["hwid_hash"] else "Unused"),x["duration_days"] or "Lifetime",x["expires_at"] or "-",x["hwid_hash"][:12] if x["hwid_hash"] else "-"))
    except Exception as e:messagebox.showerror("Error",str(e))
def create():
    try:
        d=None if days.get().strip().lower()=="lifetime" else int(days.get())
        if d is not None and not 1<=d<=36500:raise ValueError("Invalid days")
        key="FA-"+secrets.token_hex(24).upper()
        request("/rest/v1/fa_licenses","POST",{"key_hash":hashlib.sha256(key.encode()).hexdigest(),"duration_days":d,"note":note.get()})
        root.clipboard_clear();root.clipboard_append(key);root.update()
        messagebox.showinfo("Created / copied",key+"\nSave this key now; only its hash is stored online.")
        refresh()
    except Exception as e:messagebox.showerror("Error",str(e))
def modify(body):
    sel=tree.selection()
    if not sel:return
    if not messagebox.askyesno("Confirm","Apply change to selected license?"):return
    try:request("/rest/v1/fa_licenses?id=eq."+sel[0],"PATCH",body);refresh()
    except Exception as e:messagebox.showerror("Error",str(e))
ttk.Button(bar,text="Generate & Copy",command=create).pack(side="left")
actions=ttk.Frame(frame);actions.pack(fill="x",pady=8)
for name,fn in [("Refresh",refresh),("Reset HWID",lambda:modify({"hwid_hash":None})),("Revoke",lambda:modify({"revoked":True})),("Enable",lambda:modify({"revoked":False}))]:ttk.Button(actions,text=name,command=fn).pack(side="left",padx=4)
refresh();root.mainloop()
