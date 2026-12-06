import unittest
import ctypes as C
from controls import Keys, BiteGate, INPUT

class FakeUser32:
    def __init__(self): self.events=[]
    def SendInput(self,count,ptr,size):
        assert count==1 and size==C.sizeof(INPUT)
        event=C.cast(ptr,C.POINTER(INPUT)).contents
        if event.type==0:self.events.append(('mouse',event.mi.dwFlags))
        else:self.events.append(('key',event.ki.wVk,event.ki.dwFlags))
        return 1

class Tests(unittest.TestCase):
    def test_left_click_once(self):
        u=FakeUser32(); k=Keys(u,sleep=lambda _:None); k.tap('LMB')
        self.assertEqual(u.events,[('mouse',2),('mouse',4)])
    def test_mouse_hold_and_release(self):
        u=FakeUser32(); k=Keys(u); k.hold(True); k.hold(True); k.release(); k.release()
        self.assertEqual(u.events,[('mouse',2),('mouse',4)])
    def test_space_fallback(self):
        u=FakeUser32(); k=Keys(u,'SPACE',sleep=lambda _:None); k.tap('LMB'); k.hold(True); k.release()
        self.assertEqual(u.events,[('mouse',2),('mouse',4),('key',32,0),('key',32,2)])
    def test_bite_gate(self):
        g=BiteGate(); g.update('bite',0); self.assertTrue(g.claim()); self.assertFalse(g.claim()); g.update('idle',1); g.update('bite',2); self.assertFalse(g.claim()); g.update('mini',3); g.update('bite',4); self.assertTrue(g.claim())
    def test_wait_rearm(self):
        g=BiteGate(); g.claim(); g.update('wait',0); g.update('wait',.5); self.assertFalse(g.claim()); g.update('wait',1); self.assertTrue(g.claim())
    def test_tap_exception_release(self):
        def fail(_): raise RuntimeError('test')
        u=FakeUser32(); k=Keys(u,sleep=fail)
        with self.assertRaises(RuntimeError): k.tap('LMB')
        self.assertEqual(u.events,[('mouse',2),('mouse',4)])
    def test_rejected_input(self):
        u=FakeUser32();u.SendInput=lambda *args:0;k=Keys(u)
        with self.assertRaisesRegex(RuntimeError,'accepted 0/1'):k.hold(True)
        self.assertFalse(k.down)
    def test_input_structure(self):
        self.assertEqual(C.sizeof(INPUT),40 if C.sizeof(C.c_void_p)==8 else 28)
    def test_hook_duration(self):
        durations=[];Keys(FakeUser32(),sleep=durations.append).tap('LMB')
        self.assertEqual(durations,[.10])
if __name__=='__main__':unittest.main()
