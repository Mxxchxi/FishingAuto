"""Normal Win32 SendInput adapter. No game memory access or input bypass."""
import ctypes as C
from ctypes import wintypes as W
import time

# Fixed-width fields also let the structure be tested on non-Windows hosts.
DWORD=C.c_uint32; LONG=C.c_int32; WORD=C.c_uint16; ULONG_PTR=C.c_size_t
class MOUSEINPUT(C.Structure):
    _fields_=[('dx',LONG),('dy',LONG),('mouseData',DWORD),('dwFlags',DWORD),('time',DWORD),('dwExtraInfo',ULONG_PTR)]
class KEYBDINPUT(C.Structure):
    _fields_=[('wVk',WORD),('wScan',WORD),('dwFlags',DWORD),('time',DWORD),('dwExtraInfo',ULONG_PTR)]
class HARDWAREINPUT(C.Structure):
    _fields_=[('uMsg',DWORD),('wParamL',WORD),('wParamH',WORD)]
class InputUnion(C.Union):
    _fields_=[('mi',MOUSEINPUT),('ki',KEYBDINPUT),('hi',HARDWAREINPUT)]
class INPUT(C.Structure):
    _anonymous_=('data',)
    _fields_=[('type',DWORD),('data',InputUnion)]

class Keys:
    def __init__(self,user32,control='LMB',sleep=time.sleep,tap_seconds=.10):
        self.u=user32; self.control=control; self.sleep=sleep; self.tap_seconds=tap_seconds; self.down=False
    def send(self,event):
        n=self.u.SendInput(1,C.byref(event),C.sizeof(INPUT))
        if n!=1:
            code=getattr(C,'get_last_error',lambda:0)()
            raise RuntimeError(f'SendInput accepted {n}/1 events (Windows error {code}). Input stopped; check Windows permissions and server rules.')
    def key(self,vk,up=False):
        event=INPUT();event.type=1;event.ki=KEYBDINPUT(vk,0,2 if up else 0,0,0);self.send(event)
    def mouse(self,up=False):
        event=INPUT();event.type=0;event.mi=MOUSEINPUT(0,0,0,4 if up else 2,0,0);self.send(event)
    def hold(self,on):
        if on!=self.down:
            if self.control=='LMB':self.mouse(not on)
            else:self.key(32,not on)
            self.down=on
    def tap(self,k,duration=None):
        duration=self.tap_seconds if duration is None else duration
        k=k.strip().upper();self.release()
        if k=='LMB':
            self.mouse()
            try:self.sleep(duration)
            finally:self.mouse(True)
            return
        vk=32 if k=='SPACE' else (ord(k) if len(k)==1 and k.isascii() and k.isalnum() else None)
        if vk is None:return
        self.key(vk)
        try:self.sleep(duration)
        finally:self.key(vk,True)
    def release(self):self.hold(False)

class BiteGate:
    """One hook click per bite episode; brief detection dropouts do not rearm."""
    def __init__(self,rearm=1.0): self.sent=False; self.wait_since=None; self.rearm=rearm
    def update(self,state,now):
        if state in ('mini','success','failure'):
            self.sent=False; self.wait_since=None
        elif state=='wait':
            if self.wait_since is None:self.wait_since=now
            if now-self.wait_since>=self.rearm:self.sent=False
        else:self.wait_since=None
    def claim(self):
        if self.sent:return False
        self.sent=True;return True


def control_hold(error, velocity, prediction, deadband, strength, previously_held):
    predicted=error*strength+prediction*velocity
    return predicted>deadband or (previously_held and predicted>-deadband)
