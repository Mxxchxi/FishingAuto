import unittest, queue
from unittest.mock import Mock,patch
import numpy as np
import main
from bait_refill import run_refill,RefillError,RefillCancelled,RefillVision
from settings import DEFAULT

RECT=dict(left=0,top=0,width=1920,height=1080)
class TrunkTests(unittest.TestCase):
    def test_trunk_not_open_separate_from_bait(self):
        for opened in (False,True):
            tick=[0.];actions=[];logs=[]
            def scan():return {"inventory":(1,1),"storage":(2,2)} if actions and opened else {}
            def wait(dt):tick[0]+=dt
            with self.assertRaisesRegex(RefillError,"right-side worm bait" if opened else "REFILL_TRUNK_NOT_OPEN"):
                run_refill(scan,lambda k:actions.append(k),lambda p,n:actions.append((p,n)),lambda:None,wait,logs.append,clock=lambda:tick[0],timeout=.5)
            self.assertEqual(actions,["L"]);self.assertEqual("Trunk open verified" in logs,opened)
    def test_passive_focus_recovery_and_denial(self):
        stop=Mock();stop.is_set.return_value=False;stop.wait.return_value=False;log=Mock()
        for sequence,observe,expected in (([2,1],True,None),([2],False,"REFILL_FOCUS_LOST"),([2]*21,True,"REFILL_FOCUS_LOST")):
            with patch.object(main.U,"IsWindow",return_value=True),patch.object(main.U,"IsIconic",return_value=False),patch.object(main.U,"GetForegroundWindow",side_effect=sequence),patch.object(main,"region",return_value=RECT),patch.object(main.U,"SetForegroundWindow") as activate:
                if expected:
                    with self.assertRaisesRegex(RefillError,expected):main.refill_context(1,stop,RECT,observe,log)
                else:self.assertEqual(main.refill_context(1,stop,RECT,observe,log),(RECT,True))
                activate.assert_not_called()
    def test_region_change_observation_only(self):
        stop=Mock();stop.is_set.return_value=False;new={**RECT,"left":-1360};log=Mock()
        with patch.object(main.U,"IsWindow",return_value=True),patch.object(main.U,"IsIconic",return_value=False),patch.object(main.U,"GetForegroundWindow",return_value=1),patch.object(main,"region",return_value=new):
            self.assertEqual(main.refill_context(1,stop,RECT,True,log),(new,True))
            with self.assertRaisesRegex(RefillError,"REFILL_CLIENT_CHANGED"):main.refill_context(1,stop,RECT,False,log)
    def test_key_hold_and_release(self):
        for cancel in (False,True):
            e=main.Engine(dict(DEFAULT,refill_input_method="Virtual Key",refill_hold_ms=150),queue.Queue());e.keys=Mock();e.stop=Mock();e.stop.is_set.return_value=False;e.stop.wait.return_value=cancel
            cap=Mock();cap.grab.return_value=np.zeros((1080,1920,4),np.uint8)
            def sequence(scan,key,click,guard,wait,log):
                scan();key("L");return True
            with patch.object(main,"refill_context",return_value=(RECT,False)),patch.object(main,"run_refill",side_effect=sequence):
                if cancel:
                    with self.assertRaises(RefillCancelled):e.refill_bait(cap,1,RECT,RefillVision(),test=True)
                else:self.assertTrue(e.refill_bait(cap,1,RECT,RefillVision(),test=True))
            self.assertEqual(e.keys.key.call_args_list,[unittest.mock.call(ord("L"),False),unittest.mock.call(ord("L"),True)])
            e.stop.wait.assert_called_once_with(.150);e.keys.mouse.assert_not_called()
    def test_auto_refill_failure_returns_control_and_closes_own_inventory(self):
        for inventory_open in (False,True):
            engine=main.Engine(dict(DEFAULT,refill_input_method="Virtual Key"),queue.Queue())
            engine.keys=Mock()
            capture=Mock()
            capture.grab.return_value=np.zeros((1080,1920,4),np.uint8)
            vision=Mock(last_scores={},profile="legacy")
            vision.scan.side_effect=[{},{"inventory":(1,1)} if inventory_open else {}]

            def fail_after_open(scan,key,click,guard,wait,log):
                scan()
                key("L")
                raise RefillError("Bait missing")

            with patch.object(main,"refill_context",return_value=(RECT,False)),patch.object(main,"run_refill",side_effect=fail_after_open),patch.object(main,"save_refill_debug",return_value=("x","y")):
                self.assertFalse(engine.refill_bait(capture,1,RECT,vision))
            self.assertFalse(engine.stop.is_set())
            escape=unittest.mock.call(27)
            self.assertEqual(engine.keys.key.call_args_list.count(escape),int(inventory_open))
            events=[v for k,v in list(engine.events.queue) if k=="refill_event" and v["kind"]=="end"]
            self.assertEqual([event["result"] for event in events],["FAIL"])

    def test_stale_target_after_geometry_change(self):
        e=main.Engine(DEFAULT.copy(),queue.Queue());e.keys=Mock()
        cap=Mock();cap.grab.return_value=np.zeros((1080,1920,4),np.uint8)
        new={**RECT,"left":200};calls=[0]
        def context(h,stop,previous,observe,log):
            calls[0]+=1
            return (RECT,False) if calls[0]<=2 else (new,calls[0]==3)
        def sequence(scan,key,click,guard,wait,log):
            scan();guard();click((400,200),1)
        with patch.object(main,"refill_context",side_effect=context),patch.object(main,"run_refill",side_effect=sequence),patch.object(main,"save_refill_debug",return_value=("x","y")),patch.object(main.U,"SetCursorPos") as cursor:
            with self.assertRaisesRegex(RefillError,"REFILL_OBSERVATION_STALE"):e.refill_bait(cap,1,RECT,RefillVision(),test=True)
            cursor.assert_not_called();e.keys.mouse.assert_not_called()
    def test_focus_settle_duration(self):
        self.assertEqual(main.REFILL_FOCUS_SETTLE,1.0)
        e=main.Engine(DEFAULT.copy(),queue.Queue());e.keys=Mock();e.stop=Mock();e.stop.is_set.return_value=False;e.stop.wait.return_value=True
        with patch.object(main,"find_refill_window",return_value=1),patch.object(main,"focus_refill_window"):
            e.run_refill_test()
        e.stop.wait.assert_called_once_with(1.0);e.keys.key.assert_not_called()
