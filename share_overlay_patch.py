"""Patches verified V1.8 baseline for normal desktop-sharing overlays."""
def replace_once(text,old,new):
    if text.count(old)!=1:raise RuntimeError("Unexpected baseline: "+old[:100])
    return text.replace(old,new,1)

def apply(app):
    p=app/"overlay.py"
    s=p.read_text(encoding="utf-8")
    s=replace_once(s,"if not u.SetWindowDisplayAffinity(self.h,0x11):raise RuntimeError('Capture exclusion unavailable; use Debug View instead')","u.SetWindowDisplayAffinity(self.h,0)")
    s=replace_once(s,"if not u.GetWindowDisplayAffinity(self.h,C.byref(affinity)) or affinity.value!=0x11:raise RuntimeError('Capture exclusion could not be verified')","if u.GetWindowDisplayAffinity(self.h,C.byref(affinity)) and affinity.value!=0:raise RuntimeError('Unexpected capture affinity')")
    s=s.replace("# Prevent diagnostic graphics from being fed back into our own screenshot.","# Default display affinity: normal desktop sharing.")
    p.write_text(s,encoding="utf-8")
    p=app/"main.py"
    s=p.read_text(encoding="utf-8")
    s=replace_once(s,"import cv2, numpy as np, mss","import cv2, numpy as np, mss\nfrom desktop_capture import DesktopCapture")
    s=replace_once(s,"with (getattr(mss, 'MSS', None) or mss.mss)() as cap:","with DesktopCapture() as cap:")
    s=replace_once(s,"from overlay import GameOverlay, captured_overlay","from overlay import captured_overlay\nfrom unified_overlay import UnifiedGameOverlay as GameOverlay")
    # Keep original overlay contamination guard.
    p.write_text(s,encoding="utf-8")
