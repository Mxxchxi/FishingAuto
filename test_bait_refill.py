import unittest, threading
from unittest.mock import Mock, patch
import numpy as np
import cv2
from bait_refill import RefillVision, RefillSchedule, run_refill, physical_point, RefillError, RefillCancelled
from settings import DEFAULT,validate

class RefillTests(unittest.TestCase):
    def test_schedule(self):
        cfg=validate({"auto_refill_bait":True,"dry_run":False,"refill_mode":"round","refill_rounds":10,"refill_random":0})
        r=RefillSchedule(cfg,0)
        for i in range(9):r.completed(i);self.assertFalse(r.ready("idle",False,i+1))
        r.completed(10);self.assertFalse(r.ready("mini",True,11));self.assertFalse(r.ready("idle",False,12))
        self.assertEqual(r.count,10);self.assertTrue(r.ready("idle",False,12.5))
        r.finished(15);self.assertEqual(r.count,0);self.assertFalse(r.due)
    def test_random_interval_resampled_after_refill(self):
        for mode, interval in (("round", "refill_rounds"), ("time", "refill_minutes")):
            with self.subTest(mode=mode), patch("bait_refill.randint", side_effect=[10, 20]) as draw:
                cfg=validate({"auto_refill_bait":True,"dry_run":False,"refill_mode":mode,interval:20,"refill_random":10})
                refill=RefillSchedule(cfg,0)
                self.assertEqual(refill.target,10)
                refill.ready("idle",False,1)
                draw.assert_called_once_with(10,20)
                refill.finished(5)
                self.assertEqual(refill.target,20)
                self.assertEqual(draw.call_count,2)

    def test_timer_due_without_result_and_idle_resets_on_bite(self):
        refill=RefillSchedule(validate({"auto_refill_bait":True,"refill_mode":"time","refill_minutes":1,"dry_run":False}),0)
        self.assertFalse(refill.ready("idle",False,59))
        self.assertFalse(refill.ready("idle",False,60))
        self.assertTrue(refill.due)
        self.assertFalse(refill.ready("bite",False,60.4))
        self.assertFalse(refill.ready("idle",True,61))
        self.assertFalse(refill.ready("idle",False,62))
        self.assertTrue(refill.ready("idle",False,62.45))

    def test_due_refill_can_start_on_fresh_confirmed_catch(self):
        cfg=validate({"auto_refill_bait":True,"dry_run":False,"refill_mode":"round","refill_rounds":2,"refill_random":0})
        refill=RefillSchedule(cfg,0)
        refill.completed(1)
        self.assertFalse(refill.ready("success",False,1,confirmed_catch=True))
        refill.completed(2)
        self.assertFalse(refill.ready("failure",False,2))
        self.assertFalse(refill.ready("success",False,2))
        self.assertFalse(refill.ready("success",True,2,confirmed_catch=True))
        self.assertTrue(refill.ready("success",False,2,confirmed_catch=True))
        refill.finished(3)
        self.assertFalse(refill.ready("success",False,3,confirmed_catch=True))

    def test_time_and_disabled(self):
        for enabled,dry in ((False,False),(True,True)):
            r=RefillSchedule(validate({"auto_refill_bait":enabled,"dry_run":dry}),0);r.completed(9999);self.assertFalse(r.due)
        r=RefillSchedule(validate({"auto_refill_bait":True,"refill_mode":"time","refill_minutes":1,"dry_run":False}),0)
        r.completed(59);self.assertFalse(r.due);r.completed(60);self.assertTrue(r.due)
    def test_config(self):
        self.assertFalse(DEFAULT["auto_refill_bait"])
        self.assertEqual(tuple(DEFAULT[key] for key in ("refill_mode","refill_rounds","refill_minutes","refill_random")),("time",5,30,20))
        for data in ({"refill_mode":"bad"},{"refill_rounds":0},{"refill_minutes":121}):
            with self.assertRaises(ValueError):validate(data)
    def test_vision_fhd(self):
        v=RefillVision();p={"inventory":(180,115),"storage":(685,113),"bait":(711,185),"take":(568,301),"modal_bait":(563,359),"max":(784,355),"confirm":(727,452),"maxed":(795,403)}
        for state in ((),("inventory","storage","bait"),tuple(p)):
            a=np.zeros((540,960),np.uint8)
            for k in state:
                x,y=p[k];t=v.templates[k];a[y:y+t.shape[0],x:x+t.shape[1]]=t
            for size in ((1920,1080),):
                f=cv2.cvtColor(cv2.resize(a,size),cv2.COLOR_GRAY2BGR);hits=v.scan(f)
                for k in state:self.assertIn(k,hits,(k,size,hits))
                if not state:self.assertFalse(hits)
    def test_sequence_and_cancel(self):
        inv={"inventory":(1,1),"storage":(2,2),"bait":(3,3)}
        modal={**inv,"take":(4,4),"modal_bait":(5,5),"max":(6,6),"confirm":(7,7)}
        frames=[{}]+[inv]*7+[modal,modal,{**modal,"maxed":(8,8)},{**modal,"maxed":(8,8)},inv,inv,{},{}]
        actions=[]
        self.assertTrue(run_refill(lambda:frames.pop(0),lambda k:actions.append(k),lambda p,n:actions.append((p,n)),lambda:None,lambda _:None,lambda _:None))
        self.assertEqual(actions,["L",((3,3),2),((6,6),1),((7,7),1),"ESC"])
        key=Mock();click=Mock()
        def cancel():raise RefillCancelled()
        self.assertFalse(run_refill(lambda:{},key,click,cancel,lambda _:None,lambda _:None));key.assert_not_called();click.assert_not_called()
    def test_missing_bait_and_max_never_confirm(self):
        inv={"inventory":(1,1),"storage":(2,2)}
        for frames in ([{},inv],[{}]+[inv]*5+[{**inv,"bait":(3,3)},{**inv,"bait":(3,3)},{**inv,"take":(4,4),"modal_bait":(5,5),"confirm":(7,7)}]):
            tick=[0];actions=[]
            def scan():return frames.pop(0) if len(frames)>1 else frames[0]
            def wait(n):tick[0]+=n
            with self.assertRaises(RefillError):run_refill(scan,lambda k:actions.append(k),lambda p,n:actions.append((p,n)),lambda:None,wait,lambda _:None,clock=lambda:tick[0],timeout=.8)
            self.assertNotIn(((7,7),1),actions);self.assertNotIn("ESC",actions)
    def test_physical_mapping(self):
        self.assertEqual(physical_point(dict(left=-1360,top=20,width=1360,height=768),(480,270)),(-680,404))
        self.assertEqual(physical_point(dict(left=100,top=80,width=1920,height=1080),(480,270)),(1060,620))
    def test_settings_ui(self):
        from main import App
        a=App()
        try:
            a.tabs.select(a.refill_page);a.root.update()
            p=a.pro_settings;a.vars["auto_refill_bait"].set(True)
            self.assertIn("auto_refill_bait",p.changed)
            a.vars["refill_rounds"].set("0");self.assertIn("refill_rounds",p.invalid)
            p.discard();self.assertFalse(a.vars["auto_refill_bait"].get());self.assertNotIn("refill_rounds",p.invalid)
            p.set_locked(True);self.assertTrue(a.refill_panel.switch.instate(["disabled"]))
        finally:a.root.destroy()
