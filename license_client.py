import hashlib, json, os, pathlib, re, threading, queue, urllib.request, urllib.error
import tkinter as tk
from tkinter import simpledialog, messagebox
URL="https://aicwnkqgluvaxjijczfs.supabase.co/functions/v1/license-check"
CACHE=pathlib.Path(os.environ.get("LOCALAPPDATA",str(pathlib.Path.home())))/"FishingAutoLicense"/"license.txt"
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
    except Exception: return {"ok":False,"code":"NETWORK_OR_SERVER_ERROR"}
def launch(App):
    root=tk.Tk();root.withdraw()
    try: device=hwid()
    except Exception as e: messagebox.showerror("FishingAuto",str(e),parent=root);root.destroy();return
    try:key=CACHE.read_text().strip()
    except OSError:key=""
    while True:
        if not key:
            key=simpledialog.askstring("FishingAuto V1.9","Enter license key. First activation binds this Windows installation.",parent=root)
            if not key:root.destroy();return
        key=key.strip().upper()
        result=check(key,device)
        if result.get("ok"):break
        messagebox.showerror("Activation denied",result["code"],parent=root);key=""
    try:CACHE.parent.mkdir(parents=True,exist_ok=True);CACHE.write_text(key)
    except OSError:pass
    root.destroy()
    app=App(); app.root.title("FishingAuto V1.9 | Licensed")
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
