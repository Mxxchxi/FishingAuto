"""Refill L-key adapters using ordinary Windows input APIs. No automatic fallback."""
import ctypes as C
import importlib
import time
from controls import INPUT, KEYBDINPUT
from settings import REFILL_METHODS
from bait_refill import RefillError, RefillCancelled

class RefillKeyboard:
    def __init__(self,method,keys,user32):
        if method not in REFILL_METHODS:raise RefillError("REFILL_INPUT_METHOD_INVALID")
        self.method=method;self.keys=keys;self.u=user32;self.lib=None;self.controller=None
        modules={"PyAutoGUI":"pyautogui","PyDirectInput":"pydirectinput","pynput":"pynput.keyboard"}
        if method in modules:
            try:
                self.lib=importlib.import_module(modules[method])
                if method=="pynput":self.controller=self.lib.Controller()
            except Exception as exc:raise RefillError(f"REFILL_INPUT_UNAVAILABLE: {method}: {exc}") from exc
    def event(self,up):
        method=self.method
        if method=="Virtual Key":
            self.keys.key(ord("L"),up)
        elif method=="Scan Code":
            e=INPUT();e.type=1;e.ki=KEYBDINPUT(0,0x26,0x0008|(2 if up else 0),0,0);self.keys.send(e)
        elif method=="keybd_event":
            self.u.keybd_event(ord("L"),0x26,2 if up else 0,0)
        elif method in ("PyAutoGUI","PyDirectInput"):
            (self.lib.keyUp if up else self.lib.keyDown)("l",_pause=False)
        elif method=="pynput":
            (self.controller.release if up else self.controller.press)("l")
    def tap(self,hold_ms,stop,guard,log):
        guard()
        log(f"INPUT L: {self.method}; hold={hold_ms}ms")
        down_at=None
        try:
            self.event(False)
            down_at=time.perf_counter()
            # No log/GUI callbacks between down and up; requested hold is not
            # a guarantee of Windows scheduling or game event timing.
            if stop.wait(hold_ms/1000):raise RefillCancelled()
        finally:
            elapsed=(time.perf_counter()-down_at)*1000 if down_at is not None else None
            # Always attempt release even if the down call raised after dispatch.
            # Preserve library failsafes; emergency release never sends a key-down.
            try:self.event(True)
            except Exception as exc:
                log(f"INPUT L UP FAILED: {self.method}: {exc}; attempting key-up cleanup only")
                self.keys.key(ord("L"),True)
                raise RefillError(f"REFILL_INPUT_RELEASE_FAILED: {self.method}: {exc}") from exc
            if down_at is not None:
                log(f"INPUT L DOWN: {self.method} returned without error; game receipt not verified")
            log(f"INPUT L UP: {self.method} returned without error")
            if elapsed is not None:log(f"INPUT L HOLD: requested={hold_ms}ms; measured={elapsed:.1f}ms (host-side); down/up calls=1/1")
