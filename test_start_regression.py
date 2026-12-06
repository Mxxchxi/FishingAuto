import unittest, threading
from unittest.mock import patch, Mock
from main import App
import main

class StartRegression(unittest.TestCase):
    def setUp(self):
        self.app=App()
        self.addCleanup(self.app.root.destroy)
    def test_start_calls_engine_once_and_saves_first(self):
        a=self.app
        events=[]
        engine=Mock()
        worker=Mock()
        worker.is_alive.return_value=False
        worker.start.side_effect=lambda:events.append("thread_start")
        def make_engine(*args):
            events.append("engine")
            return engine
        def save():
            events.append("save")
            return True
        with patch.object(a,"save",side_effect=save), patch.object(main,"Engine",side_effect=make_engine) as ctor, patch.object(main.threading,"Thread",return_value=worker):
            a.start_button.invoke()
            self.assertEqual(events,["save","engine","thread_start"])
            self.assertIs(a.engine,engine)
            worker.is_alive.return_value=True
            a.toggle()
            ctor.assert_called_once()
            worker.start.assert_called_once()
            a.stop()
            engine.stop.set.assert_called_once()
    def test_save_failure_does_not_start(self):
        a=self.app
        with patch.object(a,"save",return_value=False),patch.object(main,"Engine") as ctor:
            a.start_button.invoke()
            ctor.assert_not_called()
            self.assertIsNone(a.worker)
    def test_hotkey_uses_same_start_path(self):
        a=self.app
        with patch.object(a,"save",return_value=True) as save,patch.object(main,"Engine"),patch.object(main.threading,"Thread") as worker:
            a.toggle()
            save.assert_called_once()
            worker.return_value.start.assert_called_once()

if __name__=="__main__":unittest.main()
