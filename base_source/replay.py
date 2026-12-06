import argparse,cv2,collections,json
from detector import Detector
p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('--every',type=int,default=12);p.add_argument('--show',action='store_true');a=p.parse_args()
c=cv2.VideoCapture(a.video);d=Detector(); counts=collections.Counter();positions=0;i=0;prior=None
if not c.isOpened():raise SystemExit('Cannot open video')
while True:
    ok=c.grab()
    if not ok:break
    if i%max(1,a.every)==0:
        ok,f=c.retrieve()
        if not ok:break
        r=d.detect(f);s=r['state'];counts[s]+=1
        if s=='mini' and r['fish'] is not None and r['bar'] is not None:positions+=1
        if s!=prior:print(f'{c.get(cv2.CAP_PROP_POS_MSEC)/1000:6.2f}s {s}');prior=s
        if a.show:
            f=cv2.resize(f,(1920,1080))
            if r['bar']:cv2.rectangle(f,(1224,r['bar'][0]),(1298,r['bar'][1]),(0,255,0),2)
            if r['fish'] is not None:cv2.circle(f,(1261,int(r['fish'])),10,(0,0,255),2)
            cv2.imshow('Replay',cv2.resize(f,(960,540)))
            if cv2.waitKey(1)==27:break
    i+=1
print(json.dumps({'sample_counts':counts,'mini_with_both_positions':positions},indent=2));c.release()
if a.show:cv2.destroyAllWindows()
