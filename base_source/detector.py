from pathlib import Path
import cv2
import numpy as np
from settings import DEFAULT

class Detector:
    def __init__(self,cfg=None):
        self.cfg=DEFAULT.copy();self.cfg.update(cfg or {})
        self.templates={p.stem:cv2.imread(str(p),0) for p in (Path(__file__).parent/'assets').glob('*.png')}
    def match(self,g,name,box):
        x,y,w,h=box; a=g[y:y+h,x:x+w]; t=self.templates[name]
        if a.shape[0]<t.shape[0] or a.shape[1]<t.shape[1]: return 0
        return float(cv2.matchTemplate(a,t,cv2.TM_CCOEFF_NORMED).max())
    def detect(self,frame):
        f=cv2.resize(frame,(1920,1080)) if frame.shape[:2]!=(1080,1920) else frame
        g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
        scores={n:self.match(g,n,b) for n,b in {'mini':(910,250,115,65),'bite':(850,550,225,80),'success':(900,540,120,80),'wait':(530,965,330,60),'failure':(855,345,210,120),'wait_cancel':(1205,965,175,65)}.items()}
        r={'scores':scores,'state':'idle','fish':None,'bar':None,'progress':None}
        if scores['mini']>self.cfg['mini_threshold']:
            r['state']='mini'
            a=f[300:795,1233:1290]; hsv=cv2.cvtColor(a,cv2.COLOR_BGR2HSV)
            mask=cv2.inRange(hsv,(0,0,183),(179,90,255)); n,lab,stats,cent=cv2.connectedComponentsWithStats(mask)
            candidates=[(s[4],float(cent[i][1]+300)) for i,s in enumerate(stats) if i and 17<=s[2]<=57 and 5<=s[3]<=35 and s[4]>=65*self.cfg['fish_threshold']/.75]
            if candidates:r['fish']=max(candidates)[1]
            # Fish threshold controls minimum white-component area; .75 retains 65 px².
            a=g[295:810,1221:1302]; maps={}
            for s in ['top','bottom']:
                vals=[]
                for i in range(3):
                    t=self.templates[f'{s}{i}']; m=cv2.matchTemplate(a,t,cv2.TM_CCOEFF_NORMED); vals.append(m.max(axis=1))
                maps[s]=np.max(vals,axis=0)
            top,bot=maps['top'],maps['bottom']; best=(-1,None,None)
            for d in range(66,106):
                v=top[:-d]+bot[d:]; k=int(v.argmax()); score=float(v[k]);
                if score>best[0]:best=(score,k,k+d)
            if best[0]>self.cfg['bar_threshold']:
                r['bar']=(295+best[1],295+best[2]+12)
            # right hand meter; estimate fill from turquoise saturation/brightness
            h=cv2.cvtColor(f[220:693,1333:1345],cv2.COLOR_BGR2HSV)
            rows=((h[:,:,1]>50)&(h[:,:,2]>85)&(h[:,:,0]>65)&(h[:,:,0]<115)).mean(axis=1)>.5
            r['progress']=float(rows.mean())
        elif scores['bite']>self.cfg['bite_threshold']:r['state']='bite'
        elif scores['failure']>self.cfg['failure_threshold']:r['state']='failure'
        elif scores['success']>self.cfg['success_threshold']:r['state']='success'
        elif scores['wait']>self.cfg['wait_threshold'] or scores['wait_cancel']>self.cfg['wait_cancel_threshold']:r['state']='wait'
        return r
