"""Opt-in refill workflow. All input uses normal Win32 controls; no game memory access."""
import time, json, os, base64, zlib
from pathlib import Path
from random import randint
from datetime import datetime, timezone
import cv2
import numpy as np
from bait_templates import load
from compact_modal_templates import load_modal, MODAL_ROIS
from detector import validate_frame
from settings import DEFAULT

REFILL_KEYS=("auto_refill_bait","refill_mode","refill_rounds","refill_minutes","refill_random","refill_input_method","refill_hold_ms","refill_focus_delay_ms")
ROIS={"inventory":(150,95,280,150),"storage":(650,95,750,155),"bait":(685,163,960,540),"take":(530,275,660,340),"modal_bait":(540,335,620,425),"max":(760,335,830,385),"confirm":(690,435,810,487),"maxed":(780,390,830,432)}
THRESHOLDS={"inventory":.91,"storage":.91,"bait":.87,"take":.91,"modal_bait":.89,"max":.91,"confirm":.91,"maxed":.92}
REFILL_TIMEOUT=10.0
REFILL_CLIENT_SIZE=(1920,1080)
# The verified FHD templates were sampled at half resolution. Retain that
# fixed internal grid; never accept or stretch an arbitrary client size.
REFILL_REFERENCE_SIZE=(960,540)
TRUNK_STABLE_SAMPLES=5
TEST_L_STABLE_SAMPLES=10

class RefillError(RuntimeError):pass
class RefillCancelled(Exception):pass

def require_refill_fhd(width,height):
    if (width,height)!=REFILL_CLIENT_SIZE:
        raise RefillError(f'REFILL_FHD_REQUIRED: actual={width}x{height}; expected=1920x1080 game client')

def is_refill_fhd(rect):
    return (rect['width'],rect['height'])==REFILL_CLIENT_SIZE

# Compact inventory reference: title-only patch (no player ID, names, or count).
# Inventory/storage/bait references retain the existing calibrated compact scale.
COMPACT_SCALE=.71
COMPACT_TITLE="eJxNks1rE0EYxv8UzWbnfWdmN7ubD+ul9QP0pHHRi4cYI2KkNvEmvRSrRU8hUbqJInirVhA9mYAeVKyiMYlYrESlSKW2F2mrtlDTzUfx3Y0Hn8MMM8zvnXeeZwAAmMpQckQE/E+cJLRILGxahiaElCE1QAIPYAyFxhBAIPcpOutDQlqxiGGZuhRChGDnDgLwanp0lA86iWs2RvNnJ4tO4ej1A+L8pfFisZgTF26VzugXb5ScY4WEtPPhIODi3WrrVLydff8M0puX3bJTyPRe6eXm+L1uJVdq3X/SytSWnIW56a8Dcw8VhYCp6sbyaTcz8Xvo8Yf41jmAVHd9stLkR9ojfP7RroGFcr0urqzuW3mxulcJMA+ovXvjZves5dYm7K1er5Z0b/9qfOJxdwQXp2Ox2ef1pdL3GZHvOWofeF07uNLNyMqPn0O2O4yQdE9OdZrgAS+/7D++frO+/GAzKVOdE0FqiX27U33LxtpZPd19Cra7vb0x1kns/vxRPfRnmB+e77Srg42GMTujp9qpgPcGVFVyFlEjS1XgSB578u32jA1HTMvSKQgMCUVRGDJAig6ASwTO/VyQNv2REpFW1DAoCCm4DBEAfTEGVALw37J/gzdzzYqahhmSRAgzGFSoi369PkBFwb+UwqZdalCaBBje5xDcVBXlL2H50LM="
COMPACT_ROIS={k:tuple(round(v*COMPACT_SCALE) for v in r) for k,r in ROIS.items()}
COMPACT_ROIS.update(inventory=(100,65,205,110),storage=(475,65,550,110),bait=(485,114,861,465))
# Use the measured FHD Take Item regions instead of scaled hypotheses.
# Keep the player inventory outside both bait ROIs.
COMPACT_ROIS.update(MODAL_ROIS)
class RefillVision:
    def __init__(self):
        self.templates=load()
        self.compact_templates={k:cv2.resize(t,None,fx=COMPACT_SCALE,fy=COMPACT_SCALE,interpolation=cv2.INTER_AREA) for k,t in self.templates.items()}
        self.compact_templates["inventory"]=np.frombuffer(zlib.decompress(base64.b64decode(COMPACT_TITLE)),np.uint8).reshape(12,49)
        self.compact_templates.update(load_modal())
        self.last_scores={};self.profile_scores={};self.profile="none"
    def _match(self,g,name,t,roi):
        x,y,x2,y2=roi
        _,score,_,loc=cv2.minMaxLoc(cv2.matchTemplate(g[y:y2,x:x2],t,cv2.TM_CCOEFF_NORMED))
        point=(x+loc[0]+t.shape[1]//2,y+loc[1]+t.shape[0]//2)
        finite=bool(np.isfinite(score));passed=finite and score>=THRESHOLDS[name]
        return {"score":round(float(score),5) if finite else None,"threshold":THRESHOLDS[name],"point":list(point),"matched":bool(passed),"roi":list(roi),"size":[t.shape[1],t.shape[0]]}
    def scan(self,frame):
        frame=validate_frame(frame,3,"REFILL_FRAME")
        require_refill_fhd(frame.shape[1],frame.shape[0])
        g=cv2.cvtColor(cv2.resize(frame,REFILL_REFERENCE_SIZE),cv2.COLOR_BGR2GRAY)
        profiles={"legacy":(self.templates,ROIS),"compact":(self.compact_templates,COMPACT_ROIS)}
        anchors={p:{k:self._match(g,k,t[k],r[k]) for k in ("inventory","storage")} for p,(t,r) in profiles.items()}
        paired=[p for p,a in anchors.items() if all(d["matched"] for d in a.values())]
        # Do not combine an inventory from one profile with storage/bait from another.
        if len(paired)==1:chosen=paired[0]
        elif len(paired)>1:chosen="legacy"
        else:
            chosen=max(profiles,key=lambda p:(sum(d["matched"] for d in anchors[p].values()),max((d["score"] or 0) for d in anchors[p].values()))) if any(d["matched"] for a in anchors.values() for d in a.values()) else "legacy"
        t,r=profiles[chosen]
        self.last_scores={**anchors[chosen],**{k:self._match(g,k,t[k],r[k]) for k in r if k not in anchors[chosen]}}
        self.profile_scores={p:a for p,a in anchors.items()}
        self.profile_scores[chosen]=self.last_scores
        self.profile=chosen if len(paired)==1 else "ambiguous" if len(paired)>1 else "unverified"
        hits={k:tuple(d["point"]) for k,d in self.last_scores.items() if d["matched"]}
        if len(paired)!=1:
            # Preserve inventory recognition (including after Confirm) and
            # modal markers for safe closure checks, but suppress bait/Storage
            # when profile evidence is ambiguous.
            hits.pop("bait",None)
            if len(paired)>1:hits.pop("storage",None)
        return hits

def score_summary(scores):
    return " | ".join(f"{name}={d['score']}/{d['threshold']} {'OK' if d['matched'] else 'MISS'} @ {tuple(d['point'])}" for name,d in scores.items())

def save_refill_debug(frame,scores,rect,reason,directory=None,profile=None):
    """Local, bounded diagnostics. Never capture a new frame on failure."""
    frame=validate_frame(frame,3,"REFILL_DEBUG_FRAME")
    folder=Path(directory) if directory is not None else Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"FishingAuto"/"refill_debug"
    folder.mkdir(parents=True,exist_ok=True)
    image=folder/"last_refill_error.png";metadata=folder/"last_refill_error.json"
    ok,encoded=cv2.imencode(".png",frame)
    if not ok:raise OSError("PNG encoding failed")
    tmp=image.with_suffix(".tmp");tmp.write_bytes(encoded.tobytes());os.replace(tmp,image)
    data={"time_utc":datetime.now(timezone.utc).isoformat(),"reason":str(reason),"client_rect":dict(rect),"frame_size":[frame.shape[1],frame.shape[0]],"reference_size":[960,540],"scores":scores,"image":image.name}
    if profile is not None:data["profile"]=profile
    tmp=metadata.with_suffix(".tmp");tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8");os.replace(tmp,metadata)
    return image,metadata

def refill_range(interval, random_offset):
    return max(1, interval - random_offset), interval

class RefillSchedule:
    """Run a due refill after a brief stretch of idle detection."""
    def __init__(self, cfg, now):
        self.enabled = bool(cfg.get("auto_refill_bait", False)) and not cfg.get("dry_run", False)
        self.mode = cfg.get("refill_mode", DEFAULT["refill_mode"])
        field = "refill_rounds" if self.mode == "round" else "refill_minutes"
        self.interval = cfg.get(field, DEFAULT[field])
        self.random_offset = cfg.get("refill_random", DEFAULT["refill_random"])
        self.finished(now)

    def update_due(self, now):
        elapsed = self.count if self.mode == "round" else (now - self.last) / 60
        self.due = self.enabled and elapsed >= self.target

    def completed(self, now):
        if self.enabled:
            self.count += 1
            self.update_due(now)

    def interrupt(self):
        self.idle = None

    def ready(self, state, active, now, *, confirmed_catch=False):
        self.update_due(now)
        if self.due and not active and state == "success" and confirmed_catch:
            return True
        if not self.due or active or state != "idle":
            self.interrupt()
            return False
        if self.idle is None:
            self.idle = now
        return now >= self.idle + .45

    def finished(self, now):
        low, high = refill_range(self.interval, self.random_offset)
        self.target = randint(low, high) if self.enabled and low < high else high
        self.count = 0
        self.last = now
        self.due = False
        self.interrupt()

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
