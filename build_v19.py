import pathlib, zipfile, hashlib, urllib.request, tempfile, shutil, subprocess, sys, json
from share_overlay_patch import apply as apply_share_overlay
root=pathlib.Path(__file__).resolve().parent
out=root/'dist';out.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
 p=pathlib.Path(tmp);app=p/'FishingAuto'
 shutil.copytree(root/'base_source',app)
 apply_share_overlay(app)
 # Manifest covers original PNG bytes without modifying images.
 assets=app/'assets'
 hashes={f.stem:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(assets.glob('*.png'))}
 assert len(hashes)==12,hashes.keys()
 (assets/'SHA256SUMS.json').write_text(json.dumps(hashes,indent=2),encoding='utf-8')
 settings=app/'settings.py'
 with settings.open('a',encoding='utf-8') as f:f.write('\nfrom approved_defaults import apply as _apply_approved_defaults\n_apply_approved_defaults(DEFAULT)\n')
 for name in ('compact_modal_templates.py','test_compact_modal.py','test_refill_fhd.py','refill_preview.py','test_refill_profiles.py','test_trunk_toggle.py','refill_keyboard.py','test_refill_keyboard.py','test_refill_trunk.py','test_refill_focus.py','refill_panel.py','test_refill_center.py','bait_templates.py','bait_refill.py','test_bait_refill.py','responsive_ui.py','test_responsive_user.py','adaptive_display.py','test_adaptive_display.py','test_adaptive_user.py','session_metrics.py','license_clock.py','test_license_clock.py','test_thai_settings.py','pro_settings.py','test_v1113.py','modern_ui.py','test_v1112.py','overlay_preview.py','test_v1111.py','test_v111.py','approved_defaults.py','test_approved_defaults.py','license_client.py','hybrid_ui.py','release_version.py','test_start_regression.py','graph_overlay.py','desktop_capture.py','test_desktop_capture.py','unified_overlay.py','test_unified_overlay.py','independent_overlay.py','test_independent_overlay.py'):shutil.copyfile(root/name,app/name)
 m=app/'main.py';s=m.read_text(encoding='utf-8');old="if __name__=='__main__':App().root.mainloop()"
 assert s.count(old)==1
 m.write_text(s.replace(old,"if __name__=='__main__':\n    from license_client import launch\n    launch(App)"),encoding='utf-8')
 subprocess.check_call([sys.executable,'-m','compileall','-q',str(app)])
 subprocess.check_call([sys.executable,'detector.py'],cwd=app)
 subprocess.check_call([sys.executable,'-m','unittest','discover','-v'],cwd=app)
 subprocess.check_call([sys.executable,'-c',"from main import App; from settings import DEFAULT; a=App(); a.root.update(); assert set(a.vars)==set(DEFAULT); from release_version import VERSION; assert VERSION in a.root.title(); a.render(); widgets=lambda w:[w]+[x for c in w.winfo_children() for x in widgets(c)]; labels=[str(x.cget('text')) for x in widgets(a.root) if x.winfo_class() in ('TButton','TCheckbutton')]; assert labels.count('START / F10')==1,labels; assert not any('preview only' in x.lower() or 'start live' in x.lower() or 'start selected' in x.lower() for x in labels),labels; assert not a.vars['dry_run'].get(); assert labels.count('Display Graph')==2; a.display_graph.set(False); a.display_statistics.set(False); a.apply_graph_display(persist=False); assert a.graph_overlay is None; assert not hasattr(a,'graph_card'); assert a.preview.winfo_manager()=='pack'; a.render(); a.root.destroy()"],cwd=app)
 if '--exe' in sys.argv:
  subprocess.check_call([
   sys.executable, '-m', 'PyInstaller', '--noconfirm', '--onefile', '--windowed',
   '--name', 'FishingAuto', '--distpath', str(out), '--workpath', str(p/'build'),
   '--specpath', str(p), '--add-data', 'assets:assets', 'main.py',
  ],cwd=app)
 target=out/'FishingAuto.zip'
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
  for f in sorted(app.rglob('*')):
   if f.is_file() and '__pycache__' not in f.parts:z.write(f,f.relative_to(p))
 # Verify the actual archive contents and CRC before releasing it.
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  for name,digest in hashes.items():
   assert hashlib.sha256(z.read('FishingAuto/assets/'+name+'.png')).hexdigest()==digest,name
  assert json.loads(z.read('FishingAuto/assets/SHA256SUMS.json'))==hashes
 (out/'SHA256SUMS.txt').write_text(hashlib.sha256(target.read_bytes()).hexdigest()+'  FishingAuto.zip\n')
