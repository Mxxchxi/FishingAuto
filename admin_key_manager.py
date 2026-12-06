import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
import urllib.request,json,hashlib,urllib.error,os,pathlib,re,ctypes
from ctypes import wintypes
from release_version import VERSION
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

root=tk.Tk();root.title(f"FishingAuto Admin Key Manager V{VERSION}");root.geometry("1000x580")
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
        key=api("create",days=d,note=note.get())["key"]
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
def double_click(event):
    row=tree.identify_row(event.y)
    if row:tree.selection_set(row);copy_selected()
tree.bind("<Double-1>",double_click)
refresh();root.mainloop()
