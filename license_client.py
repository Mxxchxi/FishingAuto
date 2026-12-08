import hashlib, json, os, pathlib, re, threading, queue, urllib.request, urllib.error
import tkinter as tk
from tkinter import messagebox, simpledialog
from release_version import VERSION
from license_clock import LicenseClock
URL="https://aicwnkqgluvaxjijczfs.supabase.co/functions/v1/license-check"
def hwid():
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r"SOFTWARE\Microsoft\Cryptography",0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as k:
        guid=winreg.QueryValueEx(k,"MachineGuid")[0]
    if not guid: raise RuntimeError("Missing MachineGuid")
    return hashlib.sha256(("FishingAuto:"+guid.strip().lower()).encode()).hexdigest()
def check(key,device):
    if not re.fullmatch(r"FA-[A-F0-9]{48}",key): return {"ok":False,"code":"INVALID_FORMAT"}
    try:
        req=urllib.request.Request(URL,data=json.dumps({"key":key,"hwid":device}).encode(),headers={"Content-Type":"application/json"},method="POST")
        with urllib.request.urlopen(req,timeout=10) as r: result=json.load(r)
        return result if isinstance(result,dict) and result.get("ok") is True and result.get("code")=="ACTIVE" else {"ok":False,"code":result.get("code","DENIED")}
    except urllib.error.HTTPError as e:
        try:return {"ok":False,"code":json.load(e).get("code","DENIED")}
        except Exception:return {"ok":False,"code":"DENIED"}
    except Exception:return {"ok":False,"code":"NETWORK_OR_SERVER_ERROR"}
def key_path():
    return pathlib.Path(os.environ.get("FISHINGAUTO_KEY_FILE",str(pathlib.Path(__file__).resolve().with_name("userkey.txt"))))
def desktop_user_key_path(home, directory):
    override = os.environ.get("FISHINGAUTO_KEY_FILE")
    legacy = [home / "key.txt", directory / "key.txt"]
    destination = home / "userkey.txt"
    if override:
        supplied = pathlib.Path(override)
        if supplied.name.lower() != "key.txt":
            return supplied
        legacy.insert(0, supplied)
        adjacent = supplied.with_name("userkey.txt")
        if adjacent.is_file():
            return adjacent
    if not destination.exists():
        for old in legacy:
            try:
                key = old.read_text(encoding="utf-8-sig").strip().upper()
            except (OSError, UnicodeError):
                continue
            if re.fullmatch(r"FA-[A-F0-9]{48}", key):
                try:
                    with destination.open("x", encoding="utf-8") as file:
                        file.write(key + "\n")
                except FileExistsError:
                    pass
                break
    return destination

def read_key_file():
    try:key=key_path().read_text(encoding="utf-8-sig").strip()
    except FileNotFoundError:return ""
    if "\n" in key or "\r" in key:raise ValueError("Enter exactly one key in userkey.txt.")
    return key
def save_entered_key(key):
    # Never replace a nonempty key file.
    if read_key_file():return
    path=key_path()
    path.write_text(key+"\n",encoding="utf-8")
def launch(App):
    root=tk.Tk();root.withdraw()
    try:
        key=read_key_file()
        entered=not key
        if entered:key=simpledialog.askstring("FishingAuto","Enter License Key",show="*",parent=root)
        if not key or not key.strip():root.destroy();return
        key=key.strip().upper()
        device=hwid()
    except Exception as e:messagebox.showerror("FishingAuto",str(e),parent=root);root.destroy();return
    result=check(key,device)
    if not result.get("ok"):
        messagebox.showerror("Activation denied",result["code"],parent=root);root.destroy();return
    if entered:
        try:save_entered_key(key)
        except OSError:messagebox.showwarning("Save failed","Activation succeeded, but userkey.txt could not be saved.",parent=root)
    root.destroy()
    app=App(); app.root.title(f"FishingAuto V{VERSION} | Licensed")
    clock=LicenseClock()
    try:clock.sync(result)
    except (KeyError,ValueError,TypeError):
        messagebox.showerror("License validation","Server time unavailable",parent=app.root);app.close();return
    results=queue.Queue()
    pending=False;closed=False;scheduled={};last_expired=False
    def schedule(name,delay,fn):
        old=scheduled.pop(name,None)
        if old is not None:app.root.after_cancel(old)
        def run():
            scheduled.pop(name,None)
            if not closed:fn()
        scheduled[name]=app.root.after(delay,run)
    def cleanup(event):
        nonlocal closed
        if event.widget is app.root:
            closed=True
            for ident in scheduled.values():
                try:app.root.after_cancel(ident)
                except tk.TclError:pass
            scheduled.clear()
    app.root.bind("<Destroy>",cleanup,add="+")
    def worker():results.put(check(key,device))
    def deny(code):
        app.license_allowed=False;app.stop()
        messagebox.showerror("License validation",code,parent=app.root)
        app.close()
    def receive():
        nonlocal pending,last_expired
        try:r=results.get_nowait()
        except queue.Empty:schedule("receive",200,receive);return
        pending=False
        if not r.get("ok"):deny(r.get("code","DENIED"));return
        try:clock.sync(r)
        except (KeyError,ValueError,TypeError):deny("Server time unavailable");return
        last_expired=False
        app.license_allowed=clock.remaining()!=0
        app.license_refresh.state(["!disabled"])
        schedule("sync",60000,recheck)
    def recheck():
        nonlocal pending
        if pending or closed:return
        pending=True;app.license_refresh.state(["disabled"])
        threading.Thread(target=worker,daemon=True).start()
        schedule("receive",200,receive)
    def tick():
        nonlocal last_expired
        value,expiry,color=clock.display()
        app.license_value.set(value);app.license_expiry.set(expiry)
        app.license_value_label.configure(foreground=color)
        if clock.remaining()==0 and not last_expired:
            last_expired=True;app.license_allowed=False;app.stop();recheck()
        schedule("tick",1000,tick)
    app.license_refresh.configure(command=recheck,state="normal")
    app.license_allowed=clock.remaining()!=0
    tick();schedule("sync",60000,recheck)
    app.root.mainloop()
