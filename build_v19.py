import pathlib, zipfile, hashlib, urllib.request, tempfile, shutil, subprocess, sys
root=pathlib.Path(__file__).resolve().parent
out=root/'dist';out.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
 p=pathlib.Path(tmp);zpath=p/'base.zip'
 urllib.request.urlretrieve('https://github.com/Mxxchxi/FishingAuto/releases/download/v1.8/FishingAuto.zip',zpath)
 assert hashlib.sha256(zpath.read_bytes()).hexdigest()=='3b2af43361b1cf1ca280586de84e073307377c9f8f140efb6d9da840ac558dcc'
 with zipfile.ZipFile(zpath) as z:z.extractall(p)
 app=p/'FishingAuto'
 for name in ('license_client.py','hybrid_ui.py','release_version.py'):shutil.copyfile(root/name,app/name)
 m=app/'main.py';s=m.read_text(encoding='utf-8');old="if __name__=='__main__':App().root.mainloop()"
 assert s.count(old)==1
 m.write_text(s.replace(old,"if __name__=='__main__':\n    from license_client import launch\n    launch(App)"),encoding='utf-8')
 subprocess.check_call([sys.executable,'-m','compileall','-q',str(app)])
 subprocess.check_call([sys.executable,'-m','unittest','discover','-v'],cwd=app)
 subprocess.check_call([sys.executable,'-c',"from main import App; from settings import DEFAULT; a=App(); a.root.update(); assert set(a.vars)==set(DEFAULT); from release_version import VERSION; assert VERSION in a.root.title(); a.render(); a.root.destroy()"],cwd=app)
 target=out/'FishingAuto.zip'
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
  for f in sorted(app.rglob('*')):
   if f.is_file() and '__pycache__' not in f.parts:z.write(f,f.relative_to(p))
 (out/'SHA256SUMS.txt').write_text(hashlib.sha256(target.read_bytes()).hexdigest()+'  FishingAuto.zip\n')
