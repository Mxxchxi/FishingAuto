import unittest,queue
from unittest.mock import Mock,patch,call
from settings import DEFAULT,REFILL_METHODS,validate
from refill_keyboard import RefillKeyboard
from bait_refill import RefillCancelled,RefillError,run_refill
from main import App,Engine
import main

class KeyboardLabTests(unittest.TestCase):
    def test_config_migration_and_validation(self):
        c=validate({"refill_rounds":25,"auto_refill_bait":True})
        self.assertEqual((c["refill_input_method"],c["refill_hold_ms"],c["refill_focus_delay_ms"]),("Scan Code",30,1000))
        self.assertEqual(c["refill_rounds"],25);self.assertTrue(c["auto_refill_bait"])
        for bad in ({"refill_input_method":"invalid"},{"refill_hold_ms":0},{"refill_focus_delay_ms":4000}):
            with self.assertRaises(ValueError):validate(bad)
    def test_six_methods(self):
        for method in REFILL_METHODS:
            keys=Mock();u=Mock();lib=Mock();stop=Mock();stop.wait.return_value=False;guard=Mock()
            with patch("refill_keyboard.importlib.import_module",return_value=lib):
                RefillKeyboard(method,keys,u).tap(150,stop,guard,Mock())
            stop.wait.assert_called_once_with(.15);guard.assert_called_once()
            if method=="Virtual Key":self.assertEqual(keys.key.call_args_list,[call(76,False),call(76,True)])
            elif method=="Scan Code":
                events=[a.args[0].ki for a in keys.send.call_args_list]
                self.assertEqual([(e.wVk,e.wScan,e.dwFlags) for e in events],[(0,0x26,8),(0,0x26,10)])
            elif method=="keybd_event":self.assertEqual(u.keybd_event.call_args_list,[call(76,0x26,0,0),call(76,0x26,2,0)])
            elif method=="pynput":
                lib.Controller.return_value.press.assert_called_once_with("l");lib.Controller.return_value.release.assert_called_once_with("l")
            else:
                lib.keyDown.assert_called_once_with("l",_pause=False);lib.keyUp.assert_called_once_with("l",_pause=False)
    def test_cancel_and_release(self):
        lib=Mock();keys=Mock();stop=Mock();stop.wait.return_value=True
        with patch("refill_keyboard.importlib.import_module",return_value=lib):
            k=RefillKeyboard("PyAutoGUI",keys,Mock())
            with self.assertRaises(RefillCancelled):k.tap(150,stop,Mock(),Mock())
        lib.keyUp.assert_called_once_with("l",_pause=False)
    def test_missing_dependency_no_fallback(self):
        keys=Mock()
        with patch("refill_keyboard.importlib.import_module",side_effect=ImportError("missing")):
            with self.assertRaisesRegex(RefillError,"INPUT_UNAVAILABLE"):RefillKeyboard("PyAutoGUI",keys,Mock())
        keys.key.assert_not_called()
    def test_release_failure_cleanup_only(self):
        lib=Mock();lib.keyUp.side_effect=RuntimeError("failsafe");keys=Mock();stop=Mock();stop.wait.return_value=False
        with patch("refill_keyboard.importlib.import_module",return_value=lib):
            with self.assertRaisesRegex(RefillError,"RELEASE_FAILED"):RefillKeyboard("PyAutoGUI",keys,Mock()).tap(150,stop,Mock(),Mock())
        keys.key.assert_called_once_with(76,True)
    def test_test_l_stops_after_trunk(self):
        frames=[{}]+[{"inventory":(1,1),"storage":(2,2)}]*10
        key=Mock();click=Mock()
        self.assertTrue(run_refill(lambda:frames.pop(0),key,click,Mock(),Mock(),Mock(),trunk_only=True))
        key.assert_called_once_with("L");click.assert_not_called()
    def test_test_l_ui_does_not_increment_count(self):
        a=App()
        try:
            p=a.refill_panel
            self.assertEqual(set(p.controls),{"refill_mode","refill_rounds","refill_minutes","refill_random"})
            self.assertEqual(a.vars["refill_input_method"].get(),"Scan Code")
            p.event(dict(kind="begin",test=True,trunk_only=True))
            p.event(dict(kind="end",test=True,trunk_only=True,result="PASS",message="Trunk verified"))
            self.assertEqual(p.total,0);self.assertEqual([v.get() for v in p.sequence],["PASS","PASS"]+["SKIP"]*5)
            with patch.object(main,"Engine") as engine,patch.object(main.threading,"Thread") as thread:
                thread.return_value.is_alive.return_value=True
                a.start_refill_test(trunk_only=True)
                self.assertTrue(engine.return_value.refill_trunk_only);self.assertTrue(p.test_l_button.instate(["disabled"]))
        finally:a.root.destroy()
    def test_focus_delay_custom(self):
        e=Engine(dict(DEFAULT,refill_focus_delay_ms=1750),queue.Queue());e.stop=Mock();e.stop.is_set.return_value=False;e.stop.wait.return_value=True;e.keys=Mock()
        with patch.object(main,"find_refill_window",return_value=1),patch.object(main,"focus_refill_window"):
            e.run_refill_test()
        e.stop.wait.assert_called_once_with(1.75);e.keys.key.assert_not_called()
