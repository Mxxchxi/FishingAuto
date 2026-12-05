import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
import urllib.request,json,hashlib,urllib.error,os,pathlib,re,base64,subprocess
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

HISTORY=pathlib.Path(os.environ.get("LOCALAPPDATA",str(pathlib.Path.home())))/"FishingAutoAdmin"/"keys.dpapi"
def dpapi(data, decrypt=False):
    script="$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Security; $b=[Convert]::FromBase64String([Console]::ReadLine()); $o=[Security.Cryptography.ProtectedData]::"+("Unprotect" if decrypt else "Protect")+"($b,$null,[Security.Cryptography.DataProtectionScope]::CurrentUser); [Console]::Write([Convert]::ToBase64String($o))"
    r=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],input=base64.b64encode(data)+b"\n",capture_output=True,check=True,timeout=20,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    return base64.b64decode(r.stdout,validate=True)
def digest(key):return hashlib.sha256(key.encode()).hexdigest()
def load_history():
    if not HISTORY.exists():return {}
    return json.loads(dpapi(HISTORY.read_bytes(),True).decode())
def remember(key):
    updated=dict(history);updated[digest(key)]=key
    HISTORY.parent.mkdir(parents=True,exist_ok=True)
    tmp=HISTORY.with_suffix(".tmp")
    tmp.write_bytes(dpapi(json.dumps(updated).encode()))
    os.replace(tmp,HISTORY)
    history.update(updated)
def copy_text(key):
    root.clipboard_clear();root.clipboard_append(key);root.update()

root=tk.Tk();root.title("FishingAuto Admin Key Manager");root.geometry("1000x580")
root.withdraw()
password=simpledialog.askstring("Admin login","Admin Key",show="*",parent=root)
if not password:root.destroy();raise SystemExit
try:api("login")
except Exception as e:messagebox.showerror("Login failed",str(e));root.destroy();raise SystemExit
root.deiconify()
try:history=load_history()
except Exception as e:messagebox.showerror("History error","Cannot decrypt local history: "+str(e));root.destroy();raise SystemExit
row_hashes={}
frame=ttk.Frame(root,padding=12);frame.pack(fill="both",expand=True)
ttk.Label(frame,text="FishingAuto / License Manager",font=("Segoe UI",18,"bold")).pack(anchor="w")
bar=ttk.Frame(frame);bar.pack(fill="x",pady=10)
days=tk.StringVar(value="30");note=tk.StringVar()
ttk.Label(bar,text="Days or lifetime").pack(side="left");ttk.Entry(bar,textvariable=days,width=12).pack(side="left",padx=5)
ttk.Label(bar,text="Note").pack(side="left");ttk.Entry(bar,textvariable=note,width=24).pack(side="left",padx=5)
tree=ttk.Treeview(frame,columns=("note","state","days","expiry","device","copy"),show="headings",selectmode="browse")
for c,w in zip(("note","state","days","expiry","device","copy"),(180,100,80,210,160,100)):tree.heading(c,text=c.title());tree.column(c,width=w)
tree.pack(fill="both",expand=True)
def refresh():
    try:
        rows=api("list")["rows"]
        tree.delete(*tree.get_children())
        row_hashes.clear()
        for x in rows:row_hashes[x["id"]]=x.get("key_hash","")
        for x in rows:tree.insert("","end",iid=x["id"],values=(x["note"],"Revoked" if x["revoked"] else ("Bound" if x["hwid_hash"] else "Unused"),x["duration_days"] or "Lifetime",x["expires_at"] or "-",x["hwid_hash"][:12] if x["hwid_hash"] else "-","Ready" if x.get("key_hash") in history else "Import needed"))
    except Exception as e:messagebox.showerror("Error",str(e))
def create():
    try:
        d=None if days.get().strip().lower()=="lifetime" else int(days.get())
        if d is not None and not 1<=d<=36500:raise ValueError("Invalid days")
        key=api("create",days=d,note=note.get())["key"]
        copy_text(key)
        try:remember(key)
        except Exception as e:messagebox.showwarning("Save failed","Key was created and copied, but local history could not be saved: "+str(e))
        messagebox.showinfo("Created / copied",key+"\nKeep a backup of this key.")
        refresh()
    except Exception as e:messagebox.showerror("Error",str(e))
def copy_selected():
    sel=tree.selection()
    if not sel:messagebox.showinfo("Copy Key","Select a license first.");return
    h=row_hashes.get(sel[0],"")
    key=history.get(h)
    if not key or digest(key)!=h:
        messagebox.showinfo("Copy Key","Original key unavailable. Use Import Existing Key if you still have it.");return
    copy_text(key)
    messagebox.showinfo("Copy Key","Copied to clipboard.")
def import_existing():
    key=simpledialog.askstring("Import Existing Key","Paste your original license key",parent=root)
    if not key:return
    key=key.strip().upper()
    if not re.fullmatch(r"FA-[A-F0-9]{48}",key) or digest(key) not in row_hashes.values():
        messagebox.showerror("Import","Key does not match any listed license.");return
    try:remember(key);refresh();messagebox.showinfo("Import","Saved to encrypted local history.")
    except Exception as e:messagebox.showerror("Import",str(e))
def modify(body):
    sel=tree.selection()
    if not sel:return
    if not messagebox.askyesno("Confirm","Apply change to selected license?"):return
    try:api("reset" if "hwid_hash" in body else ("revoke" if body["revoked"] else "enable"),id=sel[0]);refresh()
    except Exception as e:messagebox.showerror("Error",str(e))
ttk.Button(bar,text="Generate & Copy",command=create).pack(side="left")
actions=ttk.Frame(frame);actions.pack(fill="x",pady=8)
for name,fn in [("Refresh",refresh),("Copy Key",copy_selected),("Import Existing Key",import_existing),("Reset HWID",lambda:modify({"hwid_hash":None})),("Revoke",lambda:modify({"revoked":True})),("Enable",lambda:modify({"revoked":False}))]:ttk.Button(actions,text=name,command=fn).pack(side="left",padx=4)
tree.bind("<Double-1>",lambda event:copy_selected() if tree.identify_row(event.y) else None)
refresh();root.mainloop()
