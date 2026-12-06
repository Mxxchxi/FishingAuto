"""Version-specific changes to the verified V1.8 baseline for share-visible overlays."""
from pathlib import Path

def replace_once(text,old,new):
    if text.count(old)!=1:raise RuntimeError("Unexpected baseline: "+old[:100])
    return text.replace(old,new,1)

def apply(app):
    p=app/"overlay.py"
    s=p.read_text(encoding="utf-8")
    s=replace_once(s,"if not u.SetWindowDisplayAffinity(self.h,0x11):raise RuntimeError('Capture exclusion unavailable; use Debug View instead')","if not u.SetWindowDisplayAffinity(self.h,0):raise RuntimeError('Could not enable desktop sharing for overlay')")
    s=replace_once(s,"affinity.value!=0x11","affinity.value!=0")
    s=replace_once(s,"Capture exclusion could not be verified","Screen-share affinity could not be verified")
    s=s.replace("# Prevent diagnostic graphics from being fed back into our own screenshot.","# Allow desktop sharing; detector capture separately excludes layered windows.")
    p.write_text(s,encoding="utf-8")
    p=app/"main.py"
    s=p.read_text(encoding="utf-8")
    s=replace_once(s,"import cv2, numpy as np, mss","import cv2, numpy as np, mss\n# Only the app's own screen reader omits layered windows. Desktop sharing is unaffected.\nimport mss.windows as _mss_win\nif hasattr(_mss_win,'CAPTUREBLT'):_mss_win.CAPTUREBLT=0")
    # Always retain the existing contamination guard, including across UI/worker races.
    s=replace_once(s,"if self.overlay_live and captured_overlay(f):","if captured_overlay(f):")
    p.write_text(s,encoding="utf-8")
