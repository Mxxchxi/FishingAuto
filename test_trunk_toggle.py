import unittest,queue
from unittest.mock import Mock,patch
import numpy as np
from settings import DEFAULT,validate
from bait_refill import run_refill,RefillError,RefillVision,TRUNK_STABLE_SAMPLES,TEST_L_STABLE_SAMPLES
from refill_keyboard import RefillKeyboard
import main

OPEN={"inventory":(1,1),"storage":(2,2)}
RECT=dict(left=0,top=0,width=1920,height=1080)

class TrunkToggleTests(unittest.TestCase):
    def test_default_bounds_and_existing_config(self):
        self.assertEqual(DEFAULT["refill_hold_ms"],30)
        self.assertEqual(DEFAULT["refill_input_method"],"Scan Code")
        for ms in (10,30,50,1000):self.assertEqual(validate({"refill_hold_ms":ms})["refill_hold_ms"],ms)
        for ms in (9,1001):
            with self.assertRaises(ValueError):validate({"refill_hold_ms":ms})
        old=validate({"refill_input_method":"PyAutoGUI","refill_hold_ms":150,"refill_rounds":22})
        self.assertEqual((old["refill_input_method"],old["refill_hold_ms"],old["refill_rounds"]),("PyAutoGUI",150,22))
    def exercise(self,frames,test_l=True,expected=None):
        tick=[0.];key=Mock();click=Mock();logs=[]
        def scan():return frames.pop(0) if len(frames)>1 else frames[0]
        def wait(dt):tick[0]+=dt
        def run():return run_refill(scan,key,click,Mock(),wait,logs.append,clock=lambda:tick[0],timeout=2,trunk_only=test_l)
        if expected:
            with self.assertRaisesRegex(RefillError,expected):run()
        else:self.assertTrue(run())
        key.assert_called_once_with("L");click.assert_not_called()
        return logs,tick[0]
    def test_transient_open_close(self):
        logs,_=self.exercise([{},OPEN,{},{}],expected="REFILL_TRUNK_CLOSED_OR_MARKERS_LOST")
        self.assertTrue(any("TRUNK_OBSERVATION: BOTH" in x for x in logs))
        self.assertTrue(any("TRUNK_MARKERS_LOST_AFTER_OPEN" in x for x in logs))
    def test_stable_and_single_dropout(self):
        logs,elapsed=self.exercise([{},OPEN,{},OPEN])
        self.assertIn(f"TRUNK_STABLE: {TEST_L_STABLE_SAMPLES} consecutive samples",logs)
        self.assertGreaterEqual(elapsed,.9)
    def test_never_open_and_partial_markers(self):
        for frames in ([{},{}],[{},{"inventory":(1,1)}]):
            self.exercise(list(frames),expected="REFILL_TRUNK_NOT_OPEN")
    def test_partial_after_open_not_called_closed(self):
        self.exercise([{},OPEN,{"inventory":(1,1)}],expected="REFILL_TRUNK_UNSTABLE")
    def test_closes_while_waiting_for_bait(self):
        self.exercise([{}]+[OPEN]*TRUNK_STABLE_SAMPLES+[{},{}],test_l=False,expected="REFILL_TRUNK_CLOSED_OR_MARKERS_LOST")
    def test_duplicate_attempt_blocked_and_measured_hold(self):
        e=main.Engine(DEFAULT.copy(),queue.Queue());e.keys=Mock();e.stop=Mock();e.stop.is_set.return_value=False;e.stop.wait.return_value=False
        cap=Mock();cap.grab.return_value=np.zeros((1080,1920,4),np.uint8)
        def sequence(scan,key,click,guard,wait,log):
            scan();key("L");key("L")
        with patch.object(main,"refill_context",return_value=(RECT,False)),patch.object(main,"run_refill",side_effect=sequence),patch.object(main,"save_refill_debug",return_value=("x","y")):
            with self.assertRaisesRegex(RefillError,"DUPLICATE_L_BLOCKED"):e.refill_bait(cap,1,RECT,RefillVision(),test=True)
        self.assertEqual(e.keys.send.call_count,2)
        e.stop.wait.assert_called_once_with(.03)
        logs=[v for k,v in list(e.events.queue) if k=="log"]
        self.assertTrue(any("requested=30ms; measured=" in x for x in logs))
        self.assertTrue(any("attempts=1; automatic retry=0" in x for x in logs))
