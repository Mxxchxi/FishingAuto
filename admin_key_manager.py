import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
import urllib.request,json,hashlib,urllib.error,os,pathlib,re,ctypes
from ctypes import wintypes
from release_version import VERSION
from datetime import datetime, timezone, timedelta
ICT=timezone(timedelta(hours=7))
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
    class Blob(ctypes.Structure):
        _fields_=[("cbData",wintypes.DWORD),("pbData",ctypes.POINTER(ctypes.c_ubyte))]
    buf=(ctypes.c_ubyte*len(data)).from_buffer_copy(data)
    src=Blob(len(data),ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte)))
    dst=Blob()
    crypt=ctypes.WinDLL("crypt32",use_last_error=True)
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    fn=crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    fn.restype=wintypes.BOOL
    kernel.LocalFree.argtypes=[ctypes.c_void_p]
    kernel.LocalFree.restype=ctypes.c_void_p
    if not fn(ctypes.byref(src),None,None,None,None,1,ctypes.byref(dst)):raise ctypes.WinError(ctypes.get_last_error())
    try:return ctypes.string_at(dst.pbData,dst.cbData)
    finally:kernel.LocalFree(ctypes.cast(dst.pbData,ctypes.c_void_p))
def digest(key):return hashlib.sha256(key.encode()).hexdigest()
def load_history():
    if not HISTORY.exists():return {}
    return json.loads(dpapi(HISTORY.read_bytes(),True).decode())
def save_history(updated):
    HISTORY.parent.mkdir(parents=True,exist_ok=True)
    tmp=HISTORY.with_suffix(".tmp")
    tmp.write_bytes(dpapi(json.dumps(updated).encode()))
    os.replace(tmp,HISTORY)
    history.clear();history.update(updated)
def remember(key):
    updated=dict(history);updated[digest(key)]=key
    save_history(updated)
def copy_text(key):
    root.clipboard_clear();root.clipboard_append(key);root.update()
    if root.clipboard_get()!=key:raise RuntimeError("Clipboard verification failed")

def key_path():
    return pathlib.Path(os.environ.get("FISHINGAUTO_KEY_FILE",str(pathlib.Path(__file__).resolve().with_name("key.txt"))))
def read_key_file():
    try:key=key_path().read_text(encoding="utf-8-sig").strip()
    except FileNotFoundError:return ""
    if "\n" in key or "\r" in key:raise ValueError("Enter exactly one key in key.txt.")
    return key
def save_entered_key(key):
    # Never replace a nonempty key file.
    if read_key_file():return
    path=key_path()
    path.write_text(key+"\n",encoding="utf-8")

root=tk.Tk();root.title(f"FishingAuto Admin Key Manager V{VERSION}");root.geometry("1180x650");root.minsize(960,540)
root.withdraw()
try:
    password=read_key_file()
    entered=not password
    if entered:password=simpledialog.askstring("Admin login","Enter Admin Key",show="*",parent=root)
    if not password or not password.strip():root.destroy();raise SystemExit
    password=password.strip()
    api("login")
    if entered:
        try:save_entered_key(password)
        except OSError:messagebox.showwarning("Save failed","Login succeeded, but key.txt could not be saved.",parent=root)
except Exception as e:messagebox.showerror("Login failed",str(e),parent=root);root.destroy();raise SystemExit
root.deiconify()
try:history=load_history()
except Exception as e:messagebox.showerror("History error","Cannot decrypt local history: "+str(e));root.destroy();raise SystemExit
row_hashes={};cached_rows=[];server_now=None
search=tk.StringVar();status_filter=tk.StringVar(value='All')
frame=ttk.Frame(root,padding=12);frame.pack(fill="both",expand=True)
ttk.Label(frame,text="FishingAuto / License Manager",font=("Segoe UI",18,"bold")).pack(anchor="w")
bar=ttk.Frame(frame);bar.pack(fill="x",pady=10)
days=tk.StringVar(value="30");customer_name=tk.StringVar()
ttk.Label(bar,text="Days or lifetime").pack(side="left");ttk.Entry(bar,textvariable=days,width=12).pack(side="left",padx=5)
ttk.Label(bar,text="Name").pack(side="left");ttk.Entry(bar,textvariable=customer_name,width=24).pack(side="left",padx=5)
filters=ttk.Frame(frame);filters.pack(fill="x",pady=(0,6))
ttk.Label(filters,text="Search Name / ID").pack(side="left");ttk.Entry(filters,textvariable=search,width=28).pack(side="left",padx=6)
ttk.Combobox(filters,textvariable=status_filter,values=("All","Active","Unused","Expired","Revoked","Lifetime"),state="readonly",width=12).pack(side="left",padx=6)
tree=ttk.Treeview(frame,columns=("name","state","days","expiry","remaining","device","copy"),show="headings",selectmode="browse")
for c,w in zip(("name","state","days","expiry","remaining","device","copy"),(160,90,70,190,110,110,100)):tree.heading(c,text=c.title());tree.column(c,width=w)
tree.pack(fill="both",expand=True)
def parse_time(s):return datetime.fromisoformat(s.replace("Z","+00:00"))
def fmt(s):return parse_time(s).astimezone(ICT).strftime("%d %b %Y %H:%M ICT") if s else "-"
def state(x):
    if x["revoked"]:return "Revoked"
    if x["activated_at"] is None:return "Unused"
    if x["expires_at"] and parse_time(x["expires_at"])<=server_now:return "Expired"
    return "Lifetime" if x["duration_days"] is None else "Active"
def remaining(x):
    if x["duration_days"] is None:return "Lifetime"
    if not x["activated_at"]:return str(x["duration_days"])+"d (unused)"
    if not x["expires_at"]:return "Unknown"
    sec=max(0,int((parse_time(x["expires_at"])-server_now).total_seconds()))
    return f"{sec//86400}d {sec//3600%24}h {sec//60%60}m"
def render_rows(*_):
    sel=tree.selection()
    tree.delete(*tree.get_children())
    q=search.get().strip().casefold()
    for x in cached_rows:
        st=state(x)
        if q and q not in (x["note"]+" "+x["id"]).casefold():continue
        if status_filter.get()!="All" and status_filter.get()!=st:continue
        tree.insert("","end",iid=x["id"],values=(x["note"],st,x["duration_days"] or "Lifetime",fmt(x["expires_at"]),remaining(x),x["hwid_hash"][:12] if x["hwid_hash"] else "-","Ready" if x.get("key_hash") in history else "Import needed"))
    if sel and tree.exists(sel[0]):tree.selection_set(sel[0])
def refresh():
    global server_now
    try:
        r=api("list");server_now=parse_time(r["server_time"]);cached_rows[:]=r["rows"]
        row_hashes.clear()
        for x in cached_rows:row_hashes[x["id"]]=x.get("key_hash","")
        render_rows()
    except Exception as e:messagebox.showerror("Error",str(e))
search.trace_add("write",render_rows);status_filter.trace_add("write",render_rows)
def selected_id():
    sel=tree.selection()
    if not sel:messagebox.showinfo("License","Select a license first.");return None
    return sel[0]
def adjustment(mode,sign=1):
    if mode not in ("delta","timed","lifetime"):return
    i=selected_id()
    if not i:return
    fields=dict(id=i,mode=mode,days=None)
    if mode in ("delta","timed"):
        n=simpledialog.askinteger("License duration","Number of days (1–36500)",minvalue=1,maxvalue=36500,parent=root)
        if n is None:return
        fields["days"]=n*sign
    try:
        r=api("adjust_preview",**fields)
        def describe(prefix):
            d=r[prefix+"_days"];e=r[prefix+"_expiry"]
            return "Lifetime" if d is None else fmt(e) if e else str(d)+" days on activation"
        msg=f"Before: {describe('before')}\nAfter: {describe('after')}\n\nRevoked status and HWID remain unchanged. Apply?"
        if not messagebox.askyesno("Confirm license change",msg,parent=root,default="no"):return
        api("adjust_apply",token=r["token"],**fields)
        refresh();messagebox.showinfo("Updated","License adjustment saved and audited.")
    except Exception as e:messagebox.showerror("Adjustment failed",str(e))
def edit_name(event=None):
    i=selected_id()
    if not i:return
    row=next((x for x in cached_rows if x["id"]==i),None)
    if row is None:messagebox.showerror("Edit Name","Refresh the list first.");return
    old=row["note"]
    raw=simpledialog.askstring("Edit Name","Enter customer name (1–200 characters)",initialvalue=old,parent=root)
    if raw is None:return
    new=raw.strip()
    if not new or len(new)>200 or any(ord(c)<32 or 127<=ord(c)<160 for c in new):
        messagebox.showerror("Edit Name","Enter a valid name, 1–200 characters.");return
    if new==old:return
    try:
        api("rename",id=i,name=new,expected_name=old)
        refresh()
    except Exception as e:
        messagebox.showerror("Rename failed",str(e));refresh()
    return "break"
def show_history():
    i=selected_id()
    if not i:return
    try:r=api("history",id=i)
    except Exception as e:messagebox.showerror("History",str(e));return
    win=tk.Toplevel(root);win.title("License audit history");win.geometry("900x400")
    t=ttk.Treeview(win,columns=("time","operation","before","after"),show="headings")
    for c,w in zip(("time","operation","before","after"),(200,110,240,240)):t.heading(c,text=c.title());t.column(c,width=w)
    sb=ttk.Scrollbar(win,command=t.yview);t.configure(yscrollcommand=sb.set);sb.pack(side="right",fill="y");t.pack(fill="both",expand=True)
    def val(x,p):
        if x["operation"]=="rename":return x.get(p+"_name") or "(blank)"
        return "Lifetime" if x[p+"_duration"] is None else fmt(x[p+"_expiry"]) if x[p+"_expiry"] else str(x[p+"_duration"])+" days"
    for x in r["rows"]:t.insert("","end",values=(fmt(x["changed_at"]),x["operation"],val(x,"before"),val(x,"after")))
def show_key(key):
    win=tk.Toplevel(root);win.title("License Key");win.transient(root)
    ttk.Label(win,text="Select the key and press Ctrl+C, or click Copy.").pack(padx=12,pady=8)
    field=ttk.Entry(win,width=60);field.insert(0,key);field.configure(state="readonly");field.pack(padx=12,pady=8)
    field.focus_set();field.selection_range(0,"end")
    status=tk.StringVar(value="")
    def copy_again():
        try:copy_text(key);status.set("Copied and verified")
        except Exception as e:status.set(str(e))
    ttk.Button(win,text="Copy",command=copy_again).pack(pady=5)
    ttk.Label(win,textvariable=status).pack(pady=5)
    copy_again()
def create():
    try:
        d=None if days.get().strip().lower()=="lifetime" else int(days.get())
        if d is not None and not 1<=d<=36500:raise ValueError("Invalid days")
        key=api("create",days=d,note=customer_name.get())["key"]
        try:remember(key)
        except Exception as e:messagebox.showwarning("Save failed","Key was created, but local history could not be saved: "+str(e))
        show_key(key)
        refresh()
    except Exception as e:messagebox.showerror("Error",str(e))
def copy_selected():
    sel=tree.selection()
    if not sel:messagebox.showinfo("Copy Key","Select a license first.");return
    h=row_hashes.get(sel[0],"")
    key=history.get(h)
    if not key or digest(key)!=h:
        if messagebox.askyesno("Copy Key","Original key not saved on this PC. Import it now?"):import_existing(expected_hash=h)
        return
    show_key(key)
def import_existing(expected_hash=None):
    key=simpledialog.askstring("Import Existing Key","Paste your original license key",parent=root)
    if not key:return
    key=key.strip().upper()
    if not re.fullmatch(r"FA-[A-F0-9]{48}",key) or digest(key) not in row_hashes.values() or (expected_hash and digest(key)!=expected_hash):
        messagebox.showerror("Import","Key does not match any listed license.");return
    try:remember(key);refresh();show_key(key)
    except Exception as e:messagebox.showerror("Import",str(e))
def delete_selected():
    sel=tree.selection()
    if not sel:messagebox.showinfo("Delete Key","Select a license first.");return
    license_id=sel[0]
    h=row_hashes.get(license_id,"")
    name=tree.item(license_id,"values")[0]
    if not messagebox.askyesno("Permanent deletion",f"Delete license: {name or license_id}?\n\nThis permanently invalidates the key. Running clients stop at the next check. This cannot be undone.",icon="warning",default="no",parent=root):return
    try:api("delete",id=license_id)
    except Exception as e:messagebox.showerror("Delete failed",str(e));return
    if h in history:
        updated=dict(history);updated.pop(h,None)
        try:save_history(updated)
        except Exception as e:messagebox.showwarning("Local history","Server deletion succeeded, but local history cleanup failed: "+str(e))
    refresh()
    messagebox.showinfo("Deleted","License permanently deleted and invalidated.")
def modify(body):
    sel=tree.selection()
    if not sel:return
    if not messagebox.askyesno("Confirm","Apply change to selected license?"):return
    try:api("reset" if "hwid_hash" in body else ("revoke" if body["revoked"] else "enable"),id=sel[0]);refresh()
    except Exception as e:messagebox.showerror("Error",str(e))
ttk.Button(bar,text="Generate & Copy",command=create).pack(side="left")
actions=ttk.Frame(frame);actions.pack(fill="x",pady=8)
for name,fn in [("Refresh",refresh),("Copy Key",copy_selected),("Import Existing Key",import_existing),("Reset HWID",lambda:modify({"hwid_hash":None})),("Revoke",lambda:modify({"revoked":True})),("Enable",lambda:modify({"revoked":False})),("Delete Key",delete_selected)]:ttk.Button(actions,text=name,command=fn).pack(side="left",padx=4)
adjust=ttk.Frame(frame);adjust.pack(fill="x",pady=(0,8))
for name,fn in [("+ Add Days",lambda:adjustment("delta",1)),("− Remove Days",lambda:adjustment("delta",-1)),("Edit Name (F2)",edit_name),("Lifetime",lambda:adjustment("lifetime")),("Timed Key",lambda:adjustment("timed")),("Audit History",show_history)]:ttk.Button(adjust,text=name,command=fn).pack(side="left",padx=4)
def double_click(event):
    row=tree.identify_row(event.y)
    if row:tree.selection_set(row);copy_selected()
tree.bind("<Double-1>",double_click)
tree.bind("<F2>",edit_name)
refresh();root.mainloop()
