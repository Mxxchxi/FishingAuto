import pathlib, zipfile, hashlib, urllib.request, shutil, tempfile, subprocess, sys
root=pathlib.Path(__file__).resolve().parent
out=root/'dist'; out.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
 p=pathlib.Path(tmp); base=p/'base.zip'
 urllib.request.urlretrieve('https://github.com/Mxxchxi/FishingAuto/releases/download/v1.6/FishingAuto.zip',base)
 assert hashlib.sha256(base.read_bytes()).hexdigest()=='24699fb68572f95cb2663d9bfaced06bbe4f18bc14fe031f479e2339f1d4b9ab','Unexpected baseline'
 with zipfile.ZipFile(base) as z:z.extractall(p)
 app=p/'FishingAuto'
 shutil.copyfile(root/'hybrid_ui.py',app/'hybrid_ui.py')
 m=app/'main.py'; s=m.read_text(encoding='utf-8'); old="if __name__=='__main__':App().root.mainloop()"
 assert s.count(old)==1
 m.write_text(s.replace(old,"from hybrid_ui import install\ninstall(App, ROOT)\n"+old),encoding='utf-8')
 (app/'CHANGELOG_V1.8.txt').write_text('Hybrid dashboard, tuning tabs and live position graph. Original engine, defaults and overlay retained.\n')
 subprocess.check_call([sys.executable,'-m','compileall','-q',str(app)])
 subprocess.check_call([sys.executable,'-m','unittest','discover','-v'],cwd=app)
 subprocess.check_call([sys.executable,'-c',"from main import App; from settings import DEFAULT; a=App(); a.root.update(); assert set(a.vars)==set(DEFAULT); a.render(); a.open_advanced(); a.root.update_idletasks(); a.root.destroy()"],cwd=app)
 target=out/'FishingAuto.zip'
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
  for f in sorted(app.rglob('*')):
   if f.is_file() and '__pycache__' not in f.parts:z.write(f,f.relative_to(p))
 (out/'SHA256SUMS.txt').write_text(hashlib.sha256(target.read_bytes()).hexdigest()+'  FishingAuto.zip\n')
 print(target)
