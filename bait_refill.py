"""Opt-in refill workflow. All input uses normal Win32 controls; no game memory access."""
import time, json, os
from pathlib import Path
from datetime import datetime, timezone
import cv2
import numpy as np
from bait_templates import load
from detector import validate_frame

REFILL_KEYS=("auto_refill_bait","refill_mode","refill_rounds","refill_minutes","refill_input_method","refill_hold_ms","refill_focus_delay_ms")
ROIS={"inventory":(150,95,280,150),"storage":(650,95,750,155),"bait":(685,163,960,540),"take":(530,275,660,340),"modal_bait":(540,335,620,425),"max":(760,335,830,385),"confirm":(690,435,810,487),"maxed":(780,390,830,432)}
THRESHOLDS={"inventory":.91,"storage":.91,"bait":.87,"take":.91,"modal_bait":.89,"max":.91,"confirm":.91,"maxed":.92}
REFILL_TIMEOUT=10.0
TRUNK_STABLE_SAMPLES=5
TEST_L_STABLE_SAMPLES=10

class RefillError(RuntimeError):pass
class RefillCancelled(Exception):pass

class RefillVision:
    def __init__(self):self.templates=load();self.last_scores={}
    def scan(self,frame):
        frame=validate_frame(frame,3,"REFILL_FRAME")
        g=cv2.cvtColor(cv2.resize(frame,(960,540)),cv2.COLOR_BGR2GRAY)
        hits={};self.last_scores={}
        for name,(x,y,x2,y2) in ROIS.items():
            t=self.templates[name]
            _,score,_,loc=cv2.minMaxLoc(cv2.matchTemplate(g[y:y2,x:x2],t,cv2.TM_CCOEFF_NORMED))
            point=(x+loc[0]+t.shape[1]//2,y+loc[1]+t.shape[0]//2)
            finite=bool(np.isfinite(score));passed=finite and score>=THRESHOLDS[name]
            self.last_scores[name]={"score":round(float(score),5) if finite else None,"threshold":THRESHOLDS[name],"point":list(point),"matched":bool(passed),"roi":[x,y,x2,y2]}
            if passed:hits[name]=point
        return hits

def score_summary(scores):
    return " | ".join(f"{name}={d['score']}/{d['threshold']} {'OK' if d['matched'] else 'MISS'} @ {tuple(d['point'])}" for name,d in scores.items())

def save_refill_debug(frame,scores,rect,reason,directory=None):
    """Local, bounded diagnostics. Never capture a new frame on failure."""
    frame=validate_frame(frame,3,"REFILL_DEBUG_FRAME")
    folder=Path(directory) if directory is not None else Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"FishingAuto"/"refill_debug"
    folder.mkdir(parents=True,exist_ok=True)
    image=folder/"last_refill_error.png";metadata=folder/"last_refill_error.json"
    ok,encoded=cv2.imencode(".png",frame)
    if not ok:raise OSError("PNG encoding failed")
    tmp=image.with_suffix(".tmp");tmp.write_bytes(encoded.tobytes());os.replace(tmp,image)
    data={"time_utc":datetime.now(timezone.utc).isoformat(),"reason":str(reason),"client_rect":dict(rect),"frame_size":[frame.shape[1],frame.shape[0]],"reference_size":[960,540],"scores":scores,"image":image.name}
    tmp=metadata.with_suffix(".tmp");tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8");os.replace(tmp,metadata)
    return image,metadata

class RefillSchedule:
    """Count recognized round results once, and wait for a quiet post-result idle."""
    def __init__(self,cfg,now):
        self.enabled=bool(cfg.get("auto_refill_bait",False)) and not cfg.get("dry_run",False)
        self.mode=cfg.get("refill_mode","round");self.rounds=cfg.get("refill_rounds",10);self.seconds=60*cfg.get("refill_minutes",5)
        self.count=0;self.last=now;self.due=False;self.safe=False;self.idle=None
    def completed(self,now):
        if not self.enabled:return
        self.count+=1
        self.due=self.due or (self.count>=self.rounds if self.mode=="round" else now-self.last>=self.seconds)
        self.safe=self.due;self.idle=None
    def interrupt(self):
        self.safe=False;self.idle=None
    def ready(self,state,active,now):
        if not self.enabled or not self.due or not self.safe:return False
        if active or state in ("mini","bite","wait"):
            self.interrupt();return False
        if state!="idle":self.idle=None;return False
        if self.idle is None:self.idle=now
        return now-self.idle>=.45
    def finished(self,now):
        self.count=0;self.last=now;self.due=False;self.interrupt()

def physical_point(rect,point):
    x,y=point
    if not (0<=x<960 and 0<=y<540):raise RefillError("REFILL_TARGET_OUTSIDE_CLIENT")
    return (rect["left"]+min(rect["width"]-1,round(x*rect["width"]/960)),rect["top"]+min(rect["height"]-1,round(y*rect["height"]/540)))

def run_refill(scan,key,click,guard,wait,log,clock=time.monotonic,timeout=REFILL_TIMEOUT,trunk_only=False):
    """Each phase must be observed twice. No retries of clicks, no blind confirmation."""
    def get():
        guard();return scan()
    def phase(label,predicate,target=None,error=None,watch_trunk=False):
        deadline=clock()+timeout;previous=None;lost=0
        while clock()<deadline:
            hits=get()
            if watch_trunk:
                lost=lost+1 if 'inventory' not in hits and 'storage' not in hits else 0
                if lost>=2:
                    log('TRUNK_MARKERS_LOST_AFTER_OPEN: both markers absent twice while waiting for bait')
                    raise RefillError('REFILL_TRUNK_CLOSED_OR_MARKERS_LOST; no retry; inspect inventory manually')
            if predicate(hits):
                loc=hits.get(target) if target else (0,0)
                if loc is not None:
                    if previous is not None and max(abs(loc[0]-previous[0]),abs(loc[1]-previous[1]))<=4:return loc
                    previous=loc
                else:previous=None
            else:previous=None
            wait(.10)
        raise RefillError((error or "REFILL_TIMEOUT: "+label)+"; stop and inspect inventory manually")
    def verify_trunk():
        # Observe after key-up; a transition entirely inside the key hold or
        # between samples cannot be diagnosed by screen matching.
        needed=TEST_L_STABLE_SAMPLES if trunk_only else TRUNK_STABLE_SAMPLES
        deadline=clock()+timeout;started=clock()
        seen=False;stable=0;lost=0;previous=None
        while clock()<deadline:
            hits=get()
            a="inventory" in hits;b="storage" in hits
            state="BOTH" if a and b else "INVENTORY_ONLY" if a else "STORAGE_ONLY" if b else "ABSENT"
            if state!=previous:
                log(f"TRUNK_OBSERVATION: {state}; after L release {(clock()-started)*1000:.0f}ms")
                previous=state
            if a and b and "take" not in hits:
                seen=True;stable+=1;lost=0
                if stable>=needed:
                    log(f"TRUNK_STABLE: {stable} consecutive samples")
                    return
            else:
                stable=0
                lost=lost+1 if seen and not a and not b else 0
                if lost>=2:
                    log("TRUNK_MARKERS_LOST_AFTER_OPEN: both markers absent twice")
                    raise RefillError("REFILL_TRUNK_CLOSED_OR_MARKERS_LOST; no retry; inspect inventory manually")
            wait(.10)
        if seen:raise RefillError("REFILL_TRUNK_UNSTABLE: markers appeared but did not remain stable; no retry")
        raise RefillError("REFILL_TRUNK_NOT_OPEN: inventory/storage markers not verified; stop and inspect inventory manually")
    inv=lambda h:"inventory" in h
    modal=lambda h:inv(h) and all(k in h for k in ("take","modal_bait","confirm"))
    storage=lambda h:inv(h) and "storage" in h
    try:
        if "inventory" in get():raise RefillError("REFILL_INVENTORY_ALREADY_OPEN; close it and restart")
        log("Open inventory (L)");guard();key("L")
        verify_trunk()
        log("Trunk open verified")
        if trunk_only:return True
        loc=phase("right-side worm bait",lambda h:storage(h) and "take" not in h and "bait" in h,"bait",watch_trunk=True)
        log("Worm bait located");guard();click(loc,2)
        loc=phase("Take Item / MAX",lambda h:modal(h) and "max" in h,"max")
        log("Take Item verified");guard();click(loc,1)
        loc=phase("MAX slider and CONFIRM",lambda h:modal(h) and "maxed" in h,"confirm")
        log("MAX verified");guard();click(loc,1)
        phase("Take Item closed",lambda h:inv(h) and "take" not in h and "confirm" not in h)
        log("Confirm accepted by UI; transferred quantity not verified");guard();key("ESC")
        phase("Inventory closed",lambda h:"inventory" not in h and "storage" not in h and "take" not in h)
        log("Refill sequence completed");return True
    except RefillCancelled:
        log("Refill cancelled; no further input");return False
