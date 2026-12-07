"""Opt-in refill workflow. All input uses normal Win32 controls; no game memory access."""
import time
import cv2
import numpy as np
from bait_templates import load
from detector import validate_frame

REFILL_KEYS=("auto_refill_bait","refill_mode","refill_rounds","refill_minutes")
ROIS={"inventory":(150,95,280,150),"storage":(650,95,750,155),"bait":(685,163,960,540),"take":(530,275,660,340),"modal_bait":(540,335,620,425),"max":(760,335,830,385),"confirm":(690,435,810,487),"maxed":(780,390,830,432)}
THRESHOLDS={"inventory":.91,"storage":.91,"bait":.87,"take":.91,"modal_bait":.89,"max":.91,"confirm":.91,"maxed":.92}

class RefillError(RuntimeError):pass
class RefillCancelled(Exception):pass

class RefillVision:
    def __init__(self):self.templates=load()
    def scan(self,frame):
        frame=validate_frame(frame,3,"REFILL_FRAME")
        g=cv2.cvtColor(cv2.resize(frame,(960,540)),cv2.COLOR_BGR2GRAY)
        hits={}
        for name,(x,y,x2,y2) in ROIS.items():
            t=self.templates[name]
            _,score,_,loc=cv2.minMaxLoc(cv2.matchTemplate(g[y:y2,x:x2],t,cv2.TM_CCOEFF_NORMED))
            if np.isfinite(score) and score>=THRESHOLDS[name]:
                hits[name]=(x+loc[0]+t.shape[1]//2,y+loc[1]+t.shape[0]//2)
        return hits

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

def run_refill(scan,key,click,guard,wait,log,clock=time.monotonic,timeout=4.0):
    """Each phase must be observed twice. No retries of clicks, no blind confirmation."""
    def get():
        guard();return scan()
    def phase(label,predicate,target=None):
        deadline=clock()+timeout;previous=None
        while clock()<deadline:
            hits=get()
            if predicate(hits):
                loc=hits.get(target) if target else (0,0)
                if loc is not None:
                    if previous is not None and max(abs(loc[0]-previous[0]),abs(loc[1]-previous[1]))<=4:return loc
                    previous=loc
                else:previous=None
            else:previous=None
            wait(.10)
        raise RefillError("REFILL_TIMEOUT: "+label+"; stop and inspect inventory manually")
    inv=lambda h:"inventory" in h
    modal=lambda h:inv(h) and all(k in h for k in ("take","modal_bait","confirm"))
    storage=lambda h:inv(h) and "storage" in h
    try:
        if "inventory" in get():raise RefillError("REFILL_INVENTORY_ALREADY_OPEN; close it and restart")
        log("Open inventory (L)");guard();key("L")
        loc=phase("right-side worm bait",lambda h:storage(h) and "take" not in h and "bait" in h,"bait")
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
