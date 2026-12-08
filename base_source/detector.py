from pathlib import Path
import hashlib, json
import cv2
import numpy as np
from settings import DEFAULT

# Official templates; dimensions below are the existing matching ROI limits.
ASSET_DIR=Path(__file__).resolve().parent/"assets"
TEMPLATE_LIMITS={"mini":(115,65),"bite":(225,80),"success":(120,80),"wait":(330,60),"failure":(210,120),"wait_cancel":(175,65),**{f"{side}{i}":(81,410) for side in ("top","bottom") for i in range(3)}}
STATE_ROIS = {
    "mini": (910,250,115,65), "bite": (850,550,225,80),
    "success": (900,540,120,80), "wait": (530,965,330,60),
    "failure": (855,345,210,120), "wait_cancel": (1205,965,175,65),
}
class AssetError(RuntimeError):pass
class FrameError(RuntimeError):pass

def load_templates(asset_dir=None):
    root=Path(asset_dir) if asset_dir is not None else ASSET_DIR
    manifest=root/"SHA256SUMS.json"
    hashes=None
    if manifest.exists():
        try:
            hashes=json.loads(manifest.read_text(encoding="utf-8"))
            if not isinstance(hashes,dict) or set(hashes)!=set(TEMPLATE_LIMITS):raise ValueError("unexpected manifest entries")
        except (OSError,ValueError) as exc:
            raise AssetError(f"ASSET_MANIFEST_INVALID: {manifest}; reinstall complete ZIP") from exc
    templates={}
    for name,(max_w,max_h) in TEMPLATE_LIMITS.items():
        path=root/(name+".png")
        try:data=path.read_bytes()
        except FileNotFoundError as exc:raise AssetError(f"ASSET_MISSING: {path}; extract the complete ZIP") from exc
        except OSError as exc:raise AssetError(f"ASSET_READ_FAILED: {path}; {exc}") from exc
        if not data:raise AssetError(f"ASSET_EMPTY: {path}; reinstall complete ZIP")
        if hashes is not None and hashlib.sha256(data).hexdigest()!=hashes[name]:
            raise AssetError(f"ASSET_HASH_MISMATCH: {path}; reinstall complete ZIP")
        try:
            # Python reads Unicode Windows paths; OpenCV receives bytes, not a filename.
            t=cv2.imdecode(np.frombuffer(data,dtype=np.uint8),cv2.IMREAD_GRAYSCALE)
        except cv2.error as exc:raise AssetError(f"ASSET_DECODE_FAILED: {path}; invalid PNG") from exc
        if t is None or t.ndim!=2 or t.size==0 or t.dtype!=np.uint8:
            raise AssetError(f"ASSET_DECODE_FAILED: {path}; invalid PNG")
        height,width=t.shape
        if width>max_w or height>max_h:
            raise AssetError(f"ASSET_SIZE_INVALID: {path}; {width}x{height} exceeds matching ROI")
        templates[name]=t
    if len({templates[f"{s}{i}"].shape for s in ("top","bottom") for i in range(3)})!=1:
        raise AssetError(f"ASSET_SIZE_INVALID: {root}; bar templates must have equal dimensions")
    return templates

def valid_state_template(name, image):
    if name not in STATE_ROIS or image is None or image.ndim != 2 or image.dtype != np.uint8:
        return False
    height, width = image.shape
    _, _, max_width, max_height = STATE_ROIS[name]
    return 8 <= width <= max_width and 8 <= height <= max_height and image.std() >= 2

def load_personal_templates(directory):
    templates = {}
    for name in STATE_ROIS:
        try:
            with (Path(directory) / (name + ".png")).open("rb") as file:
                data = file.read(256 * 1024 + 1)
            if not data or len(data) > 256 * 1024:
                continue
            image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
            if valid_state_template(name, image):
                templates[name] = image
        except (OSError, cv2.error):
            continue
    return templates

def validate_frame(frame,channels,source="FRAME"):
    if frame is None:raise FrameError(f"{source}_EMPTY: received None")
    if not isinstance(frame,np.ndarray) or frame.size==0:raise FrameError(f"{source}_EMPTY: missing image pixels")
    if frame.ndim!=3 or frame.shape[2]!=channels or frame.dtype!=np.uint8:
        raise FrameError(f"{source}_FORMAT_INVALID: expected uint8 HxWx{channels}; got {frame.shape} {frame.dtype}")
    return frame

def find_bar_edges(top_scores, bottom_scores, edge_height, threshold):
    """Find the strongest ordered, non-overlapping edge pair at one x position."""
    if top_scores.shape[0] <= edge_height:
        return None
    # A bottom edge can pair with any top edge at least one template above.
    # Prefix maxima score all possible heights with one pass per column.
    edge_floor = threshold / 2
    top = np.where(top_scores[:-edge_height] >= edge_floor,
                   top_scores[:-edge_height], -np.inf)
    bottom = np.where(bottom_scores[edge_height:] >= edge_floor,
                      bottom_scores[edge_height:], -np.inf)
    combined = np.maximum.accumulate(top, axis=0) + bottom
    row, column = np.unravel_index(combined.argmax(), combined.shape)
    if combined[row, column] <= threshold:
        return None
    upper = int(top[:row + 1, column].argmax())
    return upper, int(row + edge_height)


class Detector:
    def __init__(self,cfg=None,asset_dir=None,personal_dir=None):
        self.cfg=DEFAULT.copy();self.cfg.update(cfg or {})
        self.templates=load_templates(asset_dir)
        self.personal_templates = load_personal_templates(personal_dir) if personal_dir is not None else {}
    def match(self,g,name,box):
        x,y,w,h=box; a=g[y:y+h,x:x+w]; t=self.personal_templates.get(name, self.templates[name])
        if a.shape[0]<t.shape[0] or a.shape[1]<t.shape[1]: return 0
        return float(cv2.matchTemplate(a,t,cv2.TM_CCOEFF_NORMED).max())
    def detect(self,frame):
        frame=validate_frame(frame,3)
        f=cv2.resize(frame,(1920,1080)) if frame.shape[:2]!=(1080,1920) else frame
        g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
        scores={n:self.match(g,n,b) for n,b in STATE_ROIS.items()}
        r={'scores':scores,'state':'idle','fish':None,'bar':None,'progress':None}
        if scores['mini']>self.cfg['mini_threshold']:
            r['state']='mini'
            a=f[300:795,1233:1290]; hsv=cv2.cvtColor(a,cv2.COLOR_BGR2HSV)
            mask=cv2.inRange(hsv,(0,0,183),(179,90,255)); n,lab,stats,cent=cv2.connectedComponentsWithStats(mask)
            candidates=[(s[4],float(cent[i][1]+300)) for i,s in enumerate(stats) if i and 17<=s[2]<=57 and 5<=s[3]<=35 and s[4]>=65*self.cfg['fish_threshold']/.75]
            if candidates:r['fish']=max(candidates)[1]
            # Fish threshold controls minimum white-component area; .75 retains 65 px².
            roi_top = 295
            bar_roi = g[roi_top:810, 1221:1302]
            edge_scores = []
            for side in ("top", "bottom"):
                matches = [
                    cv2.matchTemplate(bar_roi, self.templates[f"{side}{i}"], cv2.TM_CCOEFF_NORMED)
                    for i in range(3)
                ]
                edge_scores.append(np.maximum.reduce(matches))
            edges = find_bar_edges(*edge_scores, self.templates["top0"].shape[0],
                                   self.cfg["bar_threshold"])
            if edges is not None:
                upper, lower = edges
                r['bar'] = (roi_top + upper, roi_top + lower + 12)
            # right hand meter; estimate fill from turquoise saturation/brightness
            h=cv2.cvtColor(f[220:693,1333:1345],cv2.COLOR_BGR2HSV)
            rows=((h[:,:,1]>50)&(h[:,:,2]>85)&(h[:,:,0]>65)&(h[:,:,0]<115)).mean(axis=1)>.5
            r['progress']=float(rows.mean())
        elif scores['bite']>self.cfg['bite_threshold']:r['state']='bite'
        elif scores['failure']>self.cfg['failure_threshold']:r['state']='failure'
        elif scores['success']>self.cfg['success_threshold']:r['state']='success'
        elif scores['wait']>self.cfg['wait_threshold'] or scores['wait_cancel']>self.cfg['wait_cancel_threshold']:r['state']='wait'
        return r

if __name__=="__main__":
    import sys
    try:
        images=load_templates()
        print(f"[OK] {len(images)}/{len(TEMPLATE_LIMITS)} detection assets decoded and validated")
    except AssetError as exc:
        print(f"[ERROR] {exc}",file=sys.stderr)
        sys.exit(1)
