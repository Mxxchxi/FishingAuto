import hashlib, json, os, pathlib, re, threading, queue, urllib.request, urllib.error
import tkinter as tk
from tkinter import messagebox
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
def read_key_file():
    path = pathlib.Path(os.environ.get("FISHINGAUTO_KEY_FILE",str(pathlib.Path(__file__).resolve().with_name("key.txt"))))
    try:key=path.read_text(encoding="utf-8-sig").strip()
    except OSError:raise ValueError("Open key.txt next to the launcher and enter your key.")
    if not key or "\n" in key or "\r" in key:raise ValueError("Enter exactly one key in key.txt, then restart.")
    return key
def launch(App):
    root=tk.Tk();root.withdraw()
    try:key=read_key_file().upper();device=hwid()
    except Exception as e:messagebox.showerror("FishingAuto",str(e),parent=root);root.destroy();return
    result=check(key,device)
    if not result.get("ok"):
        messagebox.showerror("Activation denied",result["code"],parent=root);root.destroy();return
    root.destroy()
    app=App(); app.root.title("FishingAuto | Licensed")
    results=queue.Queue()
    def worker():results.put(check(key,device))
    def receive():
        try:r=results.get_nowait()
        except queue.Empty:app.root.after(200,receive);return
        if r.get("ok"):app.root.after(300000,recheck);return
        app.stop()
        messagebox.showerror("License validation",r["code"],parent=app.root)
        app.close()
    def recheck():
        threading.Thread(target=worker,daemon=True).start()
        app.root.after(200,receive)
    app.root.after(300000,recheck)
    app.root.mainloop()
