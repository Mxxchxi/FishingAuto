from adaptive_display import enable_dpi_awareness, AdaptiveDisplay
from responsive_ui import ScrollSurface, grid_flow, columns_for
enable_dpi_awareness()
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
import urllib.request,json,hashlib,urllib.error,os,pathlib,re,ctypes,sys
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
    entry = sys.executable if getattr(sys, "frozen", False) else __file__
    return pathlib.Path(os.environ.get("FISHINGAUTO_ADMIN_KEY_FILE",str(pathlib.Path(entry).resolve().with_name("adminkey.txt"))))
def read_key_file():
    try:key=key_path().read_text(encoding="utf-8-sig").strip()
    except FileNotFoundError:return ""
    if "\n" in key or "\r" in key:raise ValueError("Enter exactly one key in adminkey.txt.")
    return key
def save_entered_key(key):
    # Never replace a nonempty key file.
    if read_key_file():return
    path=key_path()
    path.write_text(key+"\n",encoding="utf-8")

root=tk.Tk();root.title(f"FishingAuto Admin Key Manager V{VERSION}");display_layout=AdaptiveDisplay(root,"admin",(1180,720),(640,460))
root.withdraw()
if getattr(sys, "frozen", False) and sys.argv[1:] == ["--verify-package"]:
    sample = b"FishingAuto Admin"
    if dpapi(dpapi(sample), decrypt=True) != sample:
        raise RuntimeError("DPAPI round trip failed")
    if key_path() != pathlib.Path(sys.executable).resolve().with_name("adminkey.txt"):
        raise RuntimeError("The key path must be beside the executable")
    root.destroy()
    raise SystemExit(0)
try:
    password=read_key_file()
    entered=not password
    if entered:password=simpledialog.askstring("Admin login","Enter Admin Key",show="*",parent=root)
    if not password or not password.strip():root.destroy();raise SystemExit
    password=password.strip()
    api("login")
    if entered:
        try:save_entered_key(password)
        except OSError:messagebox.showwarning("Save failed","Login succeeded, but adminkey.txt could not be saved.",parent=root)
except Exception as e:messagebox.showerror("Login failed",str(e),parent=root);root.destroy();raise SystemExit
root.deiconify()
try:history=load_history()
except Exception as e:messagebox.showerror("History error","Cannot decrypt local history: "+str(e));root.destroy();raise SystemExit
BG="#10131f";PANEL="#202438";FG="#e8e9f4";MUTED="#a6acc6";ACC="#a78bfa";ROW="#191d2d"
COLORS={"Active":"#4ade80","Unused":"#94a3b8","Expired":"#fb923c","Lifetime":"#c4b5fd","Revoked":"#f87171"}
root.configure(bg=BG);style=ttk.Style(root);style.theme_use("clam")
style.configure(".",background=BG,foreground=FG,font=("Segoe UI",9))
style.configure("Card.TFrame",background=PANEL)
style.configure("Card.TLabel",background=PANEL,foreground=FG)
style.configure("Muted.TLabel",background=PANEL,foreground=MUTED)
style.configure("TButton",background="#30354a",foreground=FG,padding=(6,4),bordercolor="#41465a",lightcolor="#41465a",darkcolor="#41465a")
style.map("TButton",background=[("disabled",PANEL),("active","#514078")],foreground=[("disabled","#858ba2")])
style.configure("Accent.TButton",background="#6946bd",foreground="white")
style.configure("Danger.TButton",background="#573044",foreground="#fda4af")
style.configure("TEntry",fieldbackground=ROW,foreground=FG,insertcolor=FG,padding=3,bordercolor="#41465a",lightcolor="#41465a",darkcolor="#41465a")
style.configure("TCombobox",fieldbackground=ROW,foreground=FG,arrowcolor=FG,padding=3)
style.map("TCombobox",fieldbackground=[("readonly",ROW)],foreground=[("readonly",FG)])
style.configure("Treeview",background=ROW,fieldbackground=ROW,foreground=FG,bordercolor="#41465a",rowheight=max(26,round(28*float(root.tk.call("tk","scaling"))/1.3333)))
style.configure("Treeview.Heading",background="#30354a",foreground=MUTED,padding=5,font=("Segoe UI",9,"bold"))
style.map("Treeview",background=[("selected","#514078")],foreground=[("selected","white")])
style.configure("TScrollbar",background="#41465a",troughcolor=ROW,arrowcolor=FG)
row_hashes={};cached_rows=[];server_now=None
connected=False;selected_buttons=[];sort_column=None;sort_reverse=False
connection_text=tk.StringVar(value="CONNECTING");status_text=tk.StringVar(value="Loading licenses...")
selection_text=tk.StringVar(value="Select a license");selection_detail=tk.StringVar(value="No selection")
search=tk.StringVar();status_filter=tk.StringVar(value='All')
admin_surface=ScrollSurface(root);admin_surface.pack(fill="both",expand=True)
frame=ttk.Frame(admin_surface.body,padding=7);frame.pack(fill="both",expand=True)
header=ttk.Frame(frame);header.pack(fill="x",pady=(0,6))
ttk.Label(header,text="FishingAuto Admin",font=("Segoe UI",19,"bold"),foreground=ACC).pack(side="left")
ttk.Label(header,text=f"  FUSION ADMIN / V{VERSION}",foreground=MUTED).pack(side="left")
connection_label=ttk.Label(header,textvariable=connection_text,foreground=MUTED,font=("Segoe UI",9,"bold"));connection_label.pack(side="right")
stats=ttk.Frame(frame);stats.pack(fill="x",pady=(0,6));stat_vars={};stat_cards=[]
for i,key in enumerate(("Total",*COLORS)):
    stats.columnconfigure(i,weight=1,uniform="stats")
    c=ttk.Frame(stats,style="Card.TFrame",padding=(6,3));stat_cards.append(c);c.grid(row=0,column=i,sticky="nsew",padx=2)
    stat_vars[key]=tk.StringVar(value="—")
    ttk.Label(c,text=key.upper(),style="Muted.TLabel",font=("Segoe UI",8,"bold")).pack(anchor="w")
    ttk.Label(c,textvariable=stat_vars[key],style="Card.TLabel",foreground=COLORS.get(key,ACC),font=("Segoe UI",17,"bold")).pack(anchor="w")
    def click(event,k=key):status_filter.set("All" if k=="Total" else k)
    c.bind("<Button-1>",click)
    for child in c.winfo_children():child.bind("<Button-1>",click)
footer=ttk.Frame(frame);footer.pack(side="bottom",fill="x",pady=(4,0))
ttk.Label(footer,textvariable=status_text,foreground=MUTED,font=("Segoe UI",8)).pack(side="left")
ttk.Label(footer,text="Supabase / Admin access",foreground=MUTED,font=("Segoe UI",8)).pack(side="right")
actions=ttk.Frame(frame,style="Card.TFrame",padding=(8,5));actions.pack(side="bottom",fill="x",pady=(6,0))
summary=ttk.Frame(actions,style="Card.TFrame");summary.pack(fill="x",pady=(0,3))
ttk.Label(summary,text="SELECTED LICENSE",style="Muted.TLabel",font=("Segoe UI",8,"bold")).pack(side="left")
ttk.Label(summary,textvariable=selection_text,style="Card.TLabel",foreground=ACC,font=("Segoe UI",10,"bold")).pack(side="left",padx=8)
ttk.Label(summary,textvariable=selection_detail,style="Muted.TLabel").pack(side="right")
action_grid=ttk.Frame(actions,style="Card.TFrame");action_grid.pack(fill="x")
bar=ttk.Frame(frame,style="Card.TFrame",padding=(8,5));bar.pack(fill="x",pady=(0,6))
ttk.Label(bar,text="CREATE LICENSE",style="Muted.TLabel",font=("Segoe UI",8,"bold")).pack(side="left",padx=(0,8))
days=tk.StringVar(value="30");customer_name=tk.StringVar()
ttk.Label(bar,text="Days or lifetime",style="Card.TLabel").pack(side="left");ttk.Entry(bar,textvariable=days,width=12).pack(side="left",padx=5)
ttk.Label(bar,text="Name",style="Card.TLabel").pack(side="left");ttk.Entry(bar,textvariable=customer_name,width=20).pack(side="left",fill="x",expand=True,padx=5)
filters=ttk.Frame(frame,style="Card.TFrame",padding=(8,5));filters.pack(fill="x",pady=(0,4))
ttk.Label(filters,text="Search Name / ID",style="Muted.TLabel").pack(side="left");ttk.Entry(filters,textvariable=search,width=24).pack(side="left",fill="x",expand=True,padx=6)
ttk.Combobox(filters,textvariable=status_filter,values=("All","Active","Unused","Expired","Revoked","Lifetime"),state="readonly",width=12).pack(side="left",padx=6)
record_text=tk.StringVar(value="0 records")
ttk.Label(filters,textvariable=record_text,style="Muted.TLabel").pack(side="left",padx=4)
table_frame=ttk.Frame(frame,style="Card.TFrame");table_frame.pack(fill="both",expand=True)
table_frame.rowconfigure(0,weight=1);table_frame.columnconfigure(0,weight=1)
# Table columns already have their own horizontal scrollbar. Do not let
# their combined requested width expand the entire workspace.
table_frame.configure(width=480,height=180);table_frame.grid_propagate(False)
COLUMNS=("name","state","days","expiry","remaining","device","copy")
HEADINGS=("Name","Status","Days","Expiry (ICT)","Remaining","HWID","Copy")
tree=ttk.Treeview(table_frame,columns=COLUMNS,show="headings",selectmode="browse",height=5)
for c,label,w,m in zip(COLUMNS,HEADINGS,(175,100,75,185,130,105,100),(100,70,52,145,95,75,75)):
    tree.heading(c,text=label,command=lambda k=c:sort_by(k));tree.column(c,width=w,minwidth=m,stretch=c in ("name","expiry","remaining"))
for key,color in COLORS.items():tree.tag_configure(key,foreground=color)
vscroll=ttk.Scrollbar(table_frame,orient="vertical",command=tree.yview);hscroll=ttk.Scrollbar(table_frame,orient="horizontal",command=tree.xview)
tree.configure(yscrollcommand=vscroll.set,xscrollcommand=hscroll.set)
tree.grid(row=0,column=0,sticky="nsew");vscroll.grid(row=0,column=1,sticky="ns");hscroll.grid(row=1,column=0,sticky="ew")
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
def remaining_seconds(x):
    if x["duration_days"] is None:return float("inf")
    if not x["activated_at"]:return x["duration_days"]*86400
    if not x["expires_at"]:return -1
    return max(0,(parse_time(x["expires_at"])-server_now).total_seconds())
def sort_key(x,column):
    if column=="name":return x["note"].casefold()
    if column=="state":return state(x)
    if column=="days":return x["duration_days"] if x["duration_days"] is not None else float("inf")
    if column=="expiry":return parse_time(x["expires_at"]).timestamp() if x["expires_at"] else float("inf") if x["duration_days"] is None else -1
    if column=="remaining":return remaining_seconds(x)
    if column=="device":return x["hwid_hash"] or ""
    if column=="copy":return int(x.get("key_hash") in history)
    return ""
def sort_by(column):
    global sort_column,sort_reverse
    sort_reverse=not sort_reverse if sort_column==column else False
    sort_column=column
    for c,label in zip(COLUMNS,HEADINGS):tree.heading(c,text=label+(" ▼" if sort_reverse else " ▲") if c==column else label)
    render_rows()
def selection_changed(*_):
    sel=tree.selection();x=next((r for r in cached_rows if sel and r["id"]==sel[0]),None)
    selection_text.set((x["note"] or "(unnamed)")[:32] if x else "Select a license")
    selection_detail.set(f"{state(x)} / {remaining(x)}" if x else "No selection")
    for button in selected_buttons:button.state(["!disabled"] if x and connected else ["disabled"])
def render_rows(*_):
    sel=tree.selection();tree.delete(*tree.get_children())
    q=search.get().strip().casefold()
    rows=[x for x in cached_rows if (not q or q in (x["note"]+" "+x["id"]).casefold()) and (status_filter.get()=="All" or status_filter.get()==state(x))]
    if sort_column:rows.sort(key=lambda x:sort_key(x,sort_column),reverse=sort_reverse)
    for x in rows:
        st=state(x)
        tree.insert("","end",iid=x["id"],values=(x["note"],st,x["duration_days"] or "Lifetime",fmt(x["expires_at"]),remaining(x),x["hwid_hash"][:12] if x["hwid_hash"] else "Unbound","Ready" if x.get("key_hash") in history else "Import needed"),tags=(st,))
    if sel and tree.exists(sel[0]):tree.selection_set(sel[0])
    record_text.set(f"{len(rows)} / {len(cached_rows)} records");selection_changed()
def set_connection(ok):
    global connected
    connected=ok
    connection_text.set("● CONNECTED" if ok else "● CONNECTION ERROR")
    connection_label.configure(foreground="#4ade80" if ok else "#f87171")
    for w in (generate_button,import_button):w.state(["!disabled"] if ok else ["disabled"])
    selection_changed()
def refresh():
    global server_now
    try:
        r=api("list");server_now=parse_time(r["server_time"]);cached_rows[:]=r["rows"]
        row_hashes.clear()
        for x in cached_rows:row_hashes[x["id"]]=x.get("key_hash","")
        counts={k:0 for k in COLORS}
        for x in cached_rows:counts[state(x)]+=1
        stat_vars["Total"].set(str(len(cached_rows)))
        for k,n in counts.items():stat_vars[k].set(str(n))
        set_connection(True);render_rows()
        status_text.set("Last refreshed: "+server_now.astimezone(ICT).strftime("%H:%M:%S ICT")+" | Select a row to manage")
    except Exception as e:
        set_connection(False);status_text.set("Refresh failed — cached results may be stale")
        messagebox.showerror("Error",str(e))
search.trace_add("write",render_rows);status_filter.trace_add("write",render_rows)
tree.bind("<<TreeviewSelect>>",selection_changed)
def selected_id():
    if not connected:return None
    sel=tree.selection()
    if not sel:messagebox.showinfo("License","Select a license first.");return None
    return sel[0]
def ask_days():
    win=tk.Toplevel(root);win.title("License duration");win.transient(root);win.resizable(False,False)
    p=ttk.Frame(win,padding=14);p.pack(fill="both",expand=True)
    ttk.Label(p,text="Number of days (1–36500)").pack(anchor="w")
    value=tk.StringVar(value="7");result=[None]
    entry=ttk.Entry(p,textvariable=value,width=25);entry.pack(fill="x",pady=8)
    shortcuts=ttk.Frame(p);shortcuts.pack(fill="x")
    for d in (1,7,15,30):ttk.Button(shortcuts,text=str(d)+"d",command=lambda n=d:value.set(str(n))).pack(side="left",expand=True,fill="x",padx=2)
    def accept(event=None):
        try:
            n=int(value.get())
            if not 1<=n<=36500:raise ValueError
        except ValueError:messagebox.showerror("Invalid days","Enter a whole number from 1 to 36500.",parent=win);return
        result[0]=n;win.destroy()
    buttons=ttk.Frame(p);buttons.pack(fill="x",pady=(10,0))
    ttk.Button(buttons,text="Cancel",command=win.destroy).pack(side="right",padx=3)
    ttk.Button(buttons,text="Preview",style="Accent.TButton",command=accept).pack(side="right")
    win.bind("<Return>",accept);win.bind("<Escape>",lambda e:win.destroy());win.grab_set();entry.focus_set();entry.selection_range(0,"end")
    root.wait_window(win)
    return result[0]
def adjustment(mode,sign=1):
    if mode not in ("delta","timed","lifetime"):return
    i=selected_id()
    if not i:return
    fields=dict(id=i,mode=mode,days=None)
    if mode in ("delta","timed"):
        n=ask_days()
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
    if not connected:return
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
    if not connected:return
    sel=tree.selection()
    if not sel:messagebox.showinfo("Copy Key","Select a license first.");return
    h=row_hashes.get(sel[0],"")
    key=history.get(h)
    if not key or digest(key)!=h:
        if messagebox.askyesno("Copy Key","Original key not saved on this PC. Import it now?"):import_existing(expected_hash=h)
        return
    show_key(key)
def import_existing(expected_hash=None):
    if not connected:return
    key=simpledialog.askstring("Import Existing Key","Paste your original license key",parent=root)
    if not key:return
    key=key.strip().upper()
    if not re.fullmatch(r"FA-[A-F0-9]{48}",key) or digest(key) not in row_hashes.values() or (expected_hash and digest(key)!=expected_hash):
        messagebox.showerror("Import","Key does not match any listed license.");return
    try:remember(key);refresh();show_key(key)
    except Exception as e:messagebox.showerror("Import",str(e))
def delete_selected():
    if not connected:return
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
    if not connected:return
    sel=tree.selection()
    if not sel:return
    if not messagebox.askyesno("Confirm","Apply change to selected license?"):return
    try:api("reset" if "hwid_hash" in body else ("revoke" if body["revoked"] else "enable"),id=sel[0]);refresh()
    except Exception as e:messagebox.showerror("Error",str(e))
generate_button=ttk.Button(bar,text="Generate & Copy",style="Accent.TButton",command=create);generate_button.pack(side="left",padx=(5,0))
ttk.Button(filters,text="Refresh",command=refresh).pack(side="right")
ttk.Button(filters,text="Clear",command=lambda:(search.set(""),status_filter.set("All"))).pack(side="right",padx=4)
groups=(
 ("GENERAL",(("Edit Name (F2)",edit_name),("Copy Key",copy_selected),("Audit History",show_history))),
 ("DURATION",(("+ Add Days",lambda:adjustment("delta",1)),("− Remove Days",lambda:adjustment("delta",-1)),("Lifetime",lambda:adjustment("lifetime")),("Timed Key",lambda:adjustment("timed")))),
 ("SECURITY",(("Reset HWID",lambda:modify({"hwid_hash":None})),("Revoke",lambda:modify({"revoked":True})),("Enable",lambda:modify({"revoked":False})),("Delete Key",delete_selected))),
)
action_groups=[]
for i,(title,items) in enumerate(groups):
    action_grid.columnconfigure(i,weight=1,uniform="actions")
    g=ttk.Frame(action_grid,style="Card.TFrame",padding=(3,0));action_groups.append(g);g.grid(row=0,column=i,sticky="nsew")
    ttk.Label(g,text=title,style="Muted.TLabel",font=("Segoe UI",8,"bold")).grid(row=0,column=0,columnspan=2,sticky="w",pady=(0,2))
    for j,(label,fn) in enumerate(items):
        btn=ttk.Button(g,text=label,command=fn,style="Danger.TButton" if label=="Delete Key" else "TButton")
        btn.grid(row=1+j//2,column=j%2,sticky="ew",padx=2,pady=2);g.columnconfigure(j%2,weight=1);selected_buttons.append(btn)
    if title=="GENERAL":
        import_button=ttk.Button(g,text="Import Key",command=import_existing);import_button.grid(row=2,column=1,sticky="ew",padx=2,pady=2)
def double_click(event):
    row=tree.identify_row(event.y)
    if row:tree.selection_set(row);copy_selected()
tree.bind("<Double-1>",double_click)
tree.bind("<F2>",edit_name)
bar_widgets=list(bar.winfo_children());filter_widgets=list(filters.winfo_children())
for w in bar_widgets+filter_widgets:w.pack_forget()
def layout_form(parent,widgets,width):
    for i in range(10):parent.columnconfigure(i,weight=0,minsize=0,uniform="")
    for w in widgets:w.grid_forget()
    if parent is bar:
        title,days_label,days_entry,name_label,name_entry,generate=widgets
        if width>=sum(w.winfo_reqwidth() for w in widgets)+55:
            for i,w in enumerate(widgets):w.grid(row=0,column=i,sticky="ew",padx=3,pady=2)
            parent.columnconfigure(4,weight=1)
        else:
            title.grid(row=0,column=0,columnspan=2,sticky="w",padx=3)
            name_label.grid(row=1,column=0,sticky="w",padx=3);name_entry.grid(row=1,column=1,columnspan=3,sticky="ew",padx=3)
            days_label.grid(row=2,column=0,sticky="w",padx=3);days_entry.grid(row=2,column=1,sticky="ew",padx=3)
            generate.grid(row=2,column=2,columnspan=2,sticky="ew",padx=3);parent.columnconfigure(1,weight=1)
    else:
        label,entry,combo,records,refresh_btn,clear_btn=widgets
        if width>=sum(w.winfo_reqwidth() for w in widgets)+55:
            for i,w in enumerate(widgets):w.grid(row=0,column=i,sticky="ew",padx=3,pady=2)
            parent.columnconfigure(1,weight=1)
        else:
            label.grid(row=0,column=0,sticky="w",padx=3);entry.grid(row=0,column=1,columnspan=3,sticky="ew",padx=3)
            for i,w in enumerate((combo,records,refresh_btn,clear_btn)):w.grid(row=1,column=i,sticky="ew",padx=3,pady=2)
            parent.columnconfigure(1,weight=1)
def reflow_admin(width,height):
    grid_flow(stats,stat_cards,columns_for(width-20,stat_cards,6),2,2)
    grid_flow(action_grid,action_groups,columns_for(width-25,action_groups,3),2,2)
    layout_form(bar,bar_widgets,width-20);layout_form(filters,filter_widgets,width-20)
admin_surface.callback=reflow_admin
reflow_admin(960,640)
admin_surface.bind_children()
def resize_admin(ratio):
    rowheight=max(18,round(28*ratio))
    style.configure("Treeview",rowheight=rowheight)
    table_frame.configure(height=max(125,5*rowheight+38))
    style.configure("TButton",padding=(4,2) if ratio<.95 else (6,4))
    admin_surface.last_width=None;admin_surface.queue()
def close_admin():
    display_layout.save();root.destroy()
root.protocol("WM_DELETE_WINDOW",close_admin)
display_layout.finish(resize_admin)
refresh();root.mainloop()
