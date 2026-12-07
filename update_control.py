"""Main-thread update UI; network and package operations run outside Tk."""
import os,sys,threading,queue,subprocess
import tkinter as tk
from tkinter import ttk,messagebox
from pathlib import Path
from app_storage import data_dir
from release_version import VERSION
from updater import check_release,install_release
class UpdateControl:
    def __init__(self,app):
        self.app=app;self.pending=False;self.release=None;self.staged=None;self.q=queue.Queue()
        self.info=tk.StringVar(master=app.root,value="Update: not checked")
    def worker(self,fn):
        try:self.q.put((True,fn()))
        except Exception as e:self.q.put((False,str(e)))
    def begin(self,fn,done):
        if self.pending:return
        self.pending=True;threading.Thread(target=self.worker,args=(fn,),daemon=True).start()
        def receive():
            try:ok,value=self.q.get_nowait()
            except queue.Empty:self.app.root.after(200,receive);return
            self.pending=False
            if ok:done(value)
            else:
                self.info.set("Update: "+str(value));self.app.write("Update error: "+str(value),"Update","ERROR")
        self.app.root.after(200,receive)
    def check(self,quiet=False):
        self.info.set(self.app.tr("Checking for updates..."))
        def done(r):
            self.release=r
            self.info.set(self.app.tr("No newer release found") if r is None else self.app.tr("Update available: ")+r["tag_name"])
            self.app.write(self.info.get(),"Update")
            if r and not quiet:self.offer()
        self.begin(lambda:check_release(VERSION),done)
    def offer(self):
        if self.pending:return
        if self.release is None:self.check();return
        if self.app.worker and self.app.worker.is_alive():
            messagebox.showwarning(self.app.tr("Update"),self.app.tr("Stop engine before updating."),parent=self.app.root);return
        tag=self.release["tag_name"]
        if not messagebox.askyesno(self.app.tr("Update"),self.app.tr("Download and verify new version?")+" "+tag,parent=self.app.root):return
        self.info.set(self.app.tr("Downloading update..."))
        def done(path):
            self.staged=Path(path);self.info.set(self.app.tr("Update installed side by side"))
            self.app.write("Update staged: "+tag,"Update","SUCCESS")
            if messagebox.askyesno(self.app.tr("Update"),self.app.tr("Open the new version after closing this program?"),parent=self.app.root):
                self.open_staged()
        self.begin(lambda:install_release(self.release,VERSION,data_dir()/"versions"),done)
    def open_staged(self):
        if not getattr(sys,"frozen",False) or not self.staged or not self.staged.is_file():return
        if self.app.worker and self.app.worker.is_alive():
            messagebox.showwarning(self.app.tr("Update"),self.app.tr("Stop engine before updating."),parent=self.app.root);return
        # New process waits for our process to exit before acquiring the app mutex.
        subprocess.Popen([str(self.staged),"--wait-parent",str(os.getpid())],cwd=self.staged.parent)
        self.app.close()
    def open_versions(self):
        path=data_dir()/"versions";path.mkdir(parents=True,exist_ok=True);os.startfile(path)
