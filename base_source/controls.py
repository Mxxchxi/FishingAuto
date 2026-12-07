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


def adaptive_deadband(configured, bar_height):
    """Scale tolerance below the standard 90-pixel bar in the 1080p capture."""
    return min(configured, max(1.5, configured * bar_height / 90.0))


def distance_gain(error, deadband, bar_height):
    """Increase the position gain as the fish moves beyond the center deadband."""
    distance = max(0.0, abs(error) - deadband)
    available = max(1.0, bar_height / 2 - deadband)
    return .75 + .5 * min(1.0, distance / available)


class MinigameControl:
    def __init__(self):
        self.reset()

    def reset(self):
        self.bar = None
        self.bar_time = None
        self.pending = None
        self.motion = None
        self.bar_speed = 0.0
        self.fish_speed = 0.0
        self.held = False

    @staticmethod
    def similar(previous, current, elapsed):
        height = previous[1] - previous[0]
        mid_shift = abs(sum(previous) - sum(current)) / 2
        height_shift = abs(height - (current[1] - current[0]))
        return (mid_shift <= max(12, height * .35, 1000 * elapsed)
                and height_shift <= max(8, height * .25))

    def track_bar(self, bar, now):
        if bar is None:
            self.reset()
            return None
        if self.bar_time is None or not 0 < now - self.bar_time <= .15:
            self.reset()
        elif not self.similar(self.bar, bar, now - self.bar_time):
            if self.pending is None or not self.similar(self.pending[0], bar, now - self.pending[1]):
                self.pending = (bar, now)
                return None
            self.reset()
        self.bar, self.bar_time = bar, now
        self.pending = None
        return bar

    def step(self, bar, fish, now, cfg):
        bar = self.track_bar(bar, now)
        if bar is None or fish is None:
            self.motion = None
            self.held = False
            return bar, cfg['deadband'], False

        mid = sum(bar) / 2
        height = bar[1] - bar[0]
        if self.motion is None:
            self.bar_speed = self.fish_speed = 0.0
        else:
            then, old_mid, old_fish, old_bar_speed, old_fish_speed = self.motion
            dt = max(min(.015, .5 / cfg['fps']), now - then)
            alpha = cfg['velocity_smoothing']
            limit = cfg['velocity_limit']
            bar_delta = max(-limit, min(limit, (mid - old_mid) / dt))
            fish_delta = max(-limit, min(limit, (fish - old_fish) / dt))
            self.bar_speed = alpha * old_bar_speed + (1 - alpha) * bar_delta
            self.fish_speed = alpha * old_fish_speed + (1 - alpha) * fish_delta
        self.motion = (now, mid, fish, self.bar_speed, self.fish_speed)
        horizon = cfg['prediction']
        bar_lead = max(-height * .75, min(height * .75, self.bar_speed * horizon))
        fish_lead = max(-height * .50, min(height * .50, self.fish_speed * horizon))
        deadband = adaptive_deadband(cfg['deadband'], height)
        error = mid - fish
        distance_scale = distance_gain(error, deadband, height)
        strength = cfg['control_strength'] * (1 + cfg['distance_response'] * (distance_scale - 1))
        self.held = control_hold(error, bar_lead - fish_lead, 1, deadband,
                                 strength, self.held)
        return bar, deadband, self.held
