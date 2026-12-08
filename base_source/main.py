"""Windows screen-only fishing assistant. F10 start/stop."""
from adaptive_display import enable_dpi_awareness, physical_pixels
enable_dpi_awareness()
import ctypes as C
from ctypes import wintypes as W
import json, time, threading, queue, traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import cv2, numpy as np, mss
from PIL import Image, ImageTk
from detector import Detector, validate_frame
from bait_refill import RefillSchedule, RefillVision, RefillError, RefillCancelled, run_refill, physical_point, score_summary, save_refill_debug, require_refill_fhd, is_refill_fhd
from overlay import GameOverlay, captured_overlay
from controls import Keys, BiteGate, INPUT, MinigameControl
from refill_keyboard import RefillKeyboard

ROOT=Path(__file__).parent
from app_storage import config_path, atomic_json, read_config, data_dir
from settings import DEFAULT, RANGES, ADVANCED, validate
U=C.WinDLL("user32", use_last_error=True)
U.SendInput.argtypes=[W.UINT,C.POINTER(INPUT),C.c_int]
U.SendInput.restype=W.UINT
U.GetWindowTextLengthW.argtypes=[W.HWND]
U.GetWindowTextW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
U.IsWindowVisible.argtypes=[W.HWND]
U.GetForegroundWindow.restype=W.HWND
U.IsWindow.argtypes=[W.HWND]
U.IsIconic.argtypes=[W.HWND]
U.SetForegroundWindow.argtypes=[W.HWND];U.SetForegroundWindow.restype=W.BOOL
U.ShowWindowAsync.argtypes=[W.HWND,C.c_int];U.ShowWindowAsync.restype=W.BOOL
U.GetClientRect.argtypes=[W.HWND,C.POINTER(W.RECT)]
U.ClientToScreen.argtypes=[W.HWND,C.POINTER(W.POINT)]

def window_title(h):
    n=U.GetWindowTextLengthW(h); b=C.create_unicode_buffer(n+1); U.GetWindowTextW(h,b,n+1);return b.value

def find_window(text):
    found=[]
    @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def visit(h,l):
        if U.IsWindowVisible(h):
            title=window_title(h)
            if text.lower() in title.lower() and 'FishingAuto' not in title: found.append(h)
        return True
    U.EnumWindows(visit,0)
    fg=U.GetForegroundWindow(); return fg if fg in found else (found[0] if found else None)

def find_refill_window(text):
    """Do not choose an arbitrary window if multiple matching games exist."""
    text=text.strip().casefold()
    if not text:raise RefillError("REFILL_TEST_INVALID_WINDOW_TITLE")
    found=[]
    @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def visit(h,l):
        if U.IsWindowVisible(h):
            title=window_title(h).casefold()
            if text in title and "fishingauto" not in title:found.append(h)
        return True
    U.EnumWindows(visit,0)
    fg=U.GetForegroundWindow()
    if fg in found:return fg
    if len(found)>1:raise RefillError("REFILL_TEST_MULTIPLE_WINDOWS: close other matching game windows")
    if not found:raise RefillError("REFILL_TEST_WINDOW_NOT_FOUND")
    return found[0]

def focus_refill_window(h,stop):
    """Use documented Windows activation only; fail closed if denied."""
    if stop.is_set():raise RefillCancelled()
    if not h or not U.IsWindow(h):raise RefillError("REFILL_TEST_WINDOW_NOT_FOUND")
    if U.IsIconic(h):U.ShowWindowAsync(h,9)
    if U.GetForegroundWindow()!=h:U.SetForegroundWindow(h)
    for _ in range(20):
        if stop.is_set():raise RefillCancelled()
        if not U.IsWindow(h):raise RefillError("REFILL_TEST_WINDOW_NOT_FOUND")
        if U.GetForegroundWindow()==h and not U.IsIconic(h):return
        if stop.wait(.10):raise RefillCancelled()
    raise RefillError("REFILL_TEST_FOCUS_DENIED: Windows did not activate game")

def region(h):
    with physical_pixels():
        r=W.RECT()
        if not U.GetClientRect(h,C.byref(r)):raise RuntimeError('Cannot get game client area')
        p=W.POINT(r.left,r.top);q=W.POINT(r.right,r.bottom)
        if not U.ClientToScreen(h,C.byref(p)) or not U.ClientToScreen(h,C.byref(q)):raise RuntimeError('Cannot get game client area')
        return dict(left=p.x,top=p.y,width=q.x-p.x,height=q.y-p.y)

REFILL_L_HOLD=.030
REFILL_FOCUS_SETTLE=1.0
REFILL_RECOVERY_WAIT=2.0

def refill_context(h,stop,previous,observe,log):
    """Wait only for the original game to regain focus; never steal focus mid-sequence."""
    if stop.is_set():raise RefillCancelled()
    if not U.IsWindow(h):raise RefillError("REFILL_WINDOW_CLOSED")
    fg=U.GetForegroundWindow()
    minimized=bool(U.IsIconic(h))
    if fg!=h or minimized:
        code="REFILL_GAME_MINIMIZED" if minimized else "REFILL_FOCUS_LOST"
        log(f"{code}: expected={h}, foreground={fg}; no input")
        if not observe:raise RefillError(code+"; input cancelled")
        for _ in range(round(REFILL_RECOVERY_WAIT/.10)):
            if stop.wait(.10):raise RefillCancelled()
            if not U.IsWindow(h):raise RefillError("REFILL_WINDOW_CLOSED")
            if U.GetForegroundWindow()==h and not U.IsIconic(h):
                log("REFILL_FOCUS_RECOVERED: original game foreground verified")
                break
        else:raise RefillError(code+"; original window did not recover")
        recovered=True
    else:recovered=False
    current=region(h)
    require_refill_fhd(current["width"],current["height"])
    changed=current!=previous
    if changed:
        log(f"REFILL_CLIENT_CHANGED: {previous} -> {current}")
        if not observe:raise RefillError("REFILL_CLIENT_CHANGED; stale input cancelled")
    return current,changed or recovered

class Engine:
    def __init__(self,cfg,events):
        self.cfg=cfg;self.events=events;self.latest=None;self.overlay_live=False;self.stop=threading.Event();self.keys=Keys(U,cfg['minigame_control']);self.success=0;self.fail=0;self.unknown=0;self.started=time.monotonic();self.refill_trunk_only=False
    def post(self,k,v):self.events.put((k,v))
    def refill_event(self,kind,**fields):self.post('refill_event',dict(kind=kind,**fields))
    def refill_bait(self,cap,h,rect,vision,test=False):
        self.keys.release();self.latest=None
        trunk_only=bool(test and self.refill_trunk_only)
        self.refill_event('begin',test=test,trunk_only=trunk_only)
        last_frame=None;last_scores={};last_report=-float('inf');last_rect=dict(rect)
        generation=0;seen_generation=-1;l_attempts=0;escape_attempted=False
        def diagnostic(message):
            self.refill_event("diagnostic",message=message);self.post("log","Refill: "+message)
        def guard(observe=True):
            nonlocal rect,generation
            current,changed=refill_context(h,self.stop,rect,observe,diagnostic)
            rect=current
            if changed:generation+=1
        def input_guard():
            guard(False)
            if generation!=seen_generation:raise RefillError("REFILL_OBSERVATION_STALE; fresh detection required")

        def wait(seconds):
            if self.stop.wait(seconds):raise RefillCancelled()
            guard()
        def scan():
            nonlocal last_frame,last_scores,last_report,last_rect,seen_generation
            guard()
            capture_rect=dict(rect);capture_generation=generation
            raw=validate_frame(cap.grab(capture_rect),4,"REFILL_FRAME")
            guard()
            if generation!=capture_generation:return {}
            frame=cv2.cvtColor(raw,cv2.COLOR_BGRA2BGR)
            hits=vision.scan(frame);last_frame=frame;last_scores=dict(vision.last_scores);last_rect=capture_rect
            previous=seen_generation;seen_generation=generation
            if previous>=0 and previous!=generation:hits={}

            now=time.monotonic()
            if now-last_report>=1.0:
                self.refill_event("diagnostic",message=f"Profile: {getattr(vision, 'profile', 'unknown')} | "+score_summary(last_scores));last_report=now
            return hits
        def key(name):
            nonlocal l_attempts,escape_attempted
            input_guard()
            try:
                if name=="L":
                    if l_attempts:raise RefillError("REFILL_DUPLICATE_L_BLOCKED; no second key-down")
                    l_attempts+=1
                    keyboard=RefillKeyboard(self.cfg["refill_input_method"],self.keys,U)
                    keyboard.tap(self.cfg["refill_hold_ms"],self.stop,input_guard,diagnostic)
                else:
                    escape_attempted=True
                    self.keys.key(27)
                    try:
                        if self.stop.wait(.04):raise RefillCancelled()
                    finally:self.keys.key(27,True)
                    diagnostic("INPUT ESC: SendInput returned without error")
            except RefillCancelled:raise
            except Exception as exc:raise RefillError(f"REFILL_INPUT_FAILED: {name}: {exc}") from exc
            guard()

        def click(point,count):
            input_guard()
            x,y=physical_point(rect,point)
            with physical_pixels():
                if not U.SetCursorPos(x,y):raise RefillError("REFILL_CURSOR_MOVE_FAILED")
            for i in range(count):
                input_guard();self.keys.mouse()
                try:
                    if self.stop.wait(.035):raise RefillCancelled()
                finally:self.keys.mouse(True)
                if i+1<count:
                    if self.stop.wait(.08):raise RefillCancelled()
                    input_guard()
        def log(message):
            self.post("log","Refill: "+message);self.post("status","REFILLING BAIT | "+message)
            self.refill_event("phase",message=message)
        try:
            require_refill_fhd(rect['width'],rect['height'])
            ok=run_refill(scan,key,click,guard,wait,log,trunk_only=True) if trunk_only else run_refill(scan,key,click,guard,wait,log)
            self.refill_event("end",test=test,trunk_only=trunk_only,result="PASS" if ok else "CANCELLED",message=("Trunk verified; left open for inspection" if trunk_only else "UI sequence complete; quantity not verified") if ok else "Stopped by user")
            return ok
        except RefillCancelled:
            self.refill_event("end",test=test,trunk_only=trunk_only,result="CANCELLED",message="Stopped by user")
            if test:
                raise
            return False
        except Exception as exc:
            if last_frame is not None:
                try:
                    image,meta=save_refill_debug(last_frame,last_scores,last_rect,exc,profile=getattr(vision,"profile","unknown"))
                    message="Debug saved locally: "+str(image)+" | "+str(meta)
                    self.refill_event("diagnostic",message=score_summary(last_scores));self.refill_event("diagnostic",message=message);self.post("log",message)
                except Exception as debug_exc:self.post("log","Refill debug write failed: "+str(debug_exc))
            self.refill_event("end",test=test,trunk_only=trunk_only,result="FAIL",message=str(exc))
            if test:
                raise
            if l_attempts and not escape_attempted and not self.stop.is_set():
                try:
                    # Close only UI this attempt may have opened, using a fresh observation.
                    guard(False)
                    hits=scan()
                    if "inventory" in hits:
                        diagnostic("Closing inventory after skipped refill")
                        key("ESC")
                except Exception as cleanup_exc:
                    diagnostic("Refill cleanup deferred: "+str(cleanup_exc))
            return False
        finally:
            diagnostic(f"INPUT L SUMMARY: attempts={l_attempts}; automatic retry=0 (application only)")
    def run_refill_test(self):
        """Use the same worker and stop event as the fishing engine, without casting."""
        entered=False
        try:
            self.refill_event("begin",test=True,trunk_only=self.refill_trunk_only)
            self.refill_event("focus",message="Finding and activating game window")
            self.post("status","REFILL TEST | Activating game")
            if self.stop.is_set():raise RefillCancelled()
            h=find_refill_window(self.cfg["window"])
            focus_refill_window(h,self.stop)
            self.refill_event("diagnostic",message=f"Input method: {self.cfg['refill_input_method']}; hold={self.cfg['refill_hold_ms']}ms; focus delay={self.cfg['refill_focus_delay_ms']}ms")
            if self.stop.wait(self.cfg["refill_focus_delay_ms"]/1000):raise RefillCancelled()
            title=window_title(h)
            if U.GetForegroundWindow()!=h or not U.IsWindow(h) or U.IsIconic(h) or self.cfg["window"].strip().casefold() not in title.casefold() or "fishingauto" in title.casefold():raise RefillError("REFILL_TEST_GAME_NOT_FOCUSED")
            self.refill_event("diagnostic",message="Game foreground verified")
            rect=region(h)
            require_refill_fhd(rect["width"],rect["height"])
            self.refill_event("diagnostic",message="FHD game client verified: 1920x1080 (physical pixels)")
            from desktop_capture import DesktopCapture
            with DesktopCapture() as cap:
                detector=Detector(self.cfg);vision=RefillVision()
                for i in range(2):
                    if self.stop.is_set():raise RefillCancelled()
                    if U.GetForegroundWindow()!=h or region(h)!=rect:raise RefillError("REFILL_TEST_FOCUS_CHANGED")
                    frame=cv2.cvtColor(validate_frame(cap.grab(rect),4,"REFILL_TEST_FRAME"),cv2.COLOR_BGRA2BGR)
                    if self.stop.is_set():raise RefillCancelled()
                    if U.GetForegroundWindow()!=h or region(h)!=rect:raise RefillError("REFILL_TEST_FOCUS_CHANGED")
                    if detector.detect(frame)["state"]!="idle" or vision.scan(frame).get("inventory") is not None:raise RefillError("REFILL_TEST_NOT_IDLE: close inventory and finish fishing first")
                    if self.stop.wait(.12):raise RefillCancelled()
                entered=True;self.refill_bait(cap,h,rect,vision,test=True)
        except RefillCancelled:
            if not entered:self.refill_event("end",test=True,trunk_only=self.refill_trunk_only,result="CANCELLED",message="Stopped by user")
        except Exception as exc:
            if not entered:self.refill_event("end",test=True,trunk_only=self.refill_trunk_only,result="FAIL",message=str(exc))
            self.post("error",str(exc));self.post("log",traceback.format_exc())
        finally:
            self.latest=None
            try:self.keys.release()
            except Exception as exc:self.post("log",str(exc))
            self.post("done",None)

    def run(self):
        gate=BiteGate(self.cfg['bite_rearm']); minigame=MinigameControl(); active=False; awaiting=0; last_start=0; last_wait=0; last_preview=0; counted=False; prev_state=''; h=None; sent_start=False; last_mini=0; round_started=0; timeout_reported=False; last_diag=0; last_focus=None; last_action=None; last_rect=None
        self.post('log',f"Mode: {'PREVIEW - no input' if self.cfg['dry_run'] else 'LIVE - input enabled'} | Auto Fishing={self.cfg['auto_fishing']} | Auto Minigame={self.cfg['auto_minigame']} | Control={self.cfg['minigame_control']}")
        try:
            d=Detector(self.cfg,personal_dir=data_dir()/"templates")
            refill=RefillSchedule(self.cfg,self.started);vision=RefillVision() if refill.enabled else None
            refill_clear_frames = None
            if refill.enabled:self.post('log',f'Refill enabled: {refill.mode}, target {refill.target} {"rounds" if refill.mode=="round" else "minutes"}')
            self.post('log',f'Asset check: {len(d.templates)}/12 templates ready')
            with (getattr(mss, 'MSS', None) or mss.mss)() as cap:
                while not self.stop.is_set():
                    now=time.monotonic(); cfg=self.cfg
                    fg=U.GetForegroundWindow()
                    if fg and cfg['window'].lower() in window_title(fg).lower() and 'FishingAuto' not in window_title(fg):h=fg
                    elif not h or not U.IsWindow(h):h=find_window(cfg['window'])
                    if not h or fg!=h or U.IsIconic(h):
                        self.latest=None;self.keys.release();minigame.reset();refill.interrupt()
                        if refill_clear_frames is not None:refill_clear_frames=0
                        msg=f"Window not found: {cfg['window']}" if not h else 'Game not focused: '+window_title(h)
                        if msg!=last_focus:self.post('log',msg);last_focus=msg
                        self.post('status',msg);self.stop.wait(.15);continue
                    if last_focus!='focused':self.post('log','Game focused: '+window_title(h));last_focus='focused'
                    rect=region(h)
                    if rect!=last_rect:
                        minigame.reset();refill.interrupt()
                        if refill_clear_frames is not None:refill_clear_frames=0
                        self.post('log',f'Capture client: {rect}');last_rect=rect
                    if rect['width']<640 or rect['height']<360 or abs(rect['width']/max(1,rect['height'])-16/9)>.09:
                        self.latest=None;self.keys.release();minigame.reset();refill.interrupt();self.post('status',f"Unsupported client: {rect['width']}x{rect['height']} (use 16:9)");self.stop.wait(.3);continue
                    raw=validate_frame(cap.grab(rect),4,'CAPTURE_FRAME');f=cv2.cvtColor(raw,cv2.COLOR_BGRA2BGR);f=cv2.resize(f,(1920,1080));
                    if self.overlay_live and captured_overlay(f):
                        if refill_clear_frames is not None:refill_clear_frames=0
                        self.latest=None;self.keys.release();minigame.reset();refill.interrupt();self.overlay_live=False;self.post('overlay_error','Overlay appeared in capture; disabled to prevent false detections.');self.stop.wait(.15);continue
                    if refill_clear_frames is not None:
                        # Confirm the inventory is closed before handing input back to fishing.
                        hits=vision.scan(f) if is_refill_fhd(rect) else None
                        if hits is None or {"inventory","storage","take","confirm"}.intersection(hits):
                            refill_clear_frames=0
                        else:
                            refill_clear_frames+=1
                        if refill_clear_frames<2:
                            self.post('status','REFILL SKIPPED | Waiting for inventory to close')
                            self.stop.wait(.10);continue
                        refill_clear_frames=None
                    r=d.detect(f);s=r['state'];dry=cfg['dry_run']; action='release'; control=cfg['minigame_control']; gate.update(s,now)
                    if s!=prev_state or now-last_diag>=3:
                        scores=' '.join(f'{k}={v:.2f}' for k,v in r['scores'].items())
                        self.post('log',f"Detect {s.upper()} | {scores} | fish={r['fish']} bar={r['bar']}");last_diag=now
                    if s in ('wait','bite','mini'):refill.interrupt()
                    if s=='wait':last_wait=now;sent_start=False
                    if s=='bite':
                        last_wait=now
                        if cfg['auto_fishing'] and (dry or (not self.stop.is_set() and U.GetForegroundWindow()==h)) and gate.claim():
                            self.keys.release()
                            if not dry:self.keys.tap('LMB',cfg['hook_ms']/1000)
                            self.post('log','Bite: LMB x1 '+('(preview: no input)' if dry else '(SendInput accepted DOWN + UP)'))
                            action='hook LMB'
                    if s=='mini':
                        last_mini=now
                        if not active:active=True;counted=False;minigame.reset();round_started=now;timeout_reported=False;self.post('log','Minigame detected')
                        awaiting=now;last_wait=now
                        if now-round_started>cfg['timeout']:
                            self.keys.release();minigame.reset()
                            self.latest=(h,rect,r,'timeout',time.monotonic())
                            if not timeout_reported:self.post('log',f'Minigame timeout: released {control}; waiting for game to recover');timeout_reported=True
                            if not cfg['auto_recovery']:self.stop.set()
                            self.stop.wait(.1);continue
                        if cfg['auto_minigame']:
                            r['bar'], r['control_deadband'], on = minigame.step(r['bar'], r['fish'], now, cfg)
                            if r['fish'] is not None and r['bar'] is not None:
                                action = f'hold {control}' if on else f'release {control}'
                                if not dry and not self.stop.is_set() and U.GetForegroundWindow()==h:self.keys.hold(on)
                                else:self.keys.release()
                            else:
                                self.keys.release()
                                action='release: missing fish/bar'
                        else:
                            minigame.reset()
                            self.keys.release()
                            action='release: Auto Minigame off'
                    else:
                        self.keys.release();minigame.reset()
                        confirmed_catch = s == 'success' and active and not counted
                        if s in ('success','failure') and active and not counted:
                            if s=='success':self.success+=1;self.post('log','Catch confirmed')
                            else:self.fail+=1;self.post('log','Fish escaped: failure confirmed')
                            counted=True;active=False;last_wait=now;refill.completed(now)
                            if s=='failure' and not cfg['auto_recovery']:self.stop.set()
                            if not cfg['auto_restart']:
                                self.post('log','Auto Restart off: stopping');self.stop.set()
                        elif active and now-last_mini>cfg['result_timeout']:
                            self.unknown+=1;active=False;self.post('log','Result not recognized; counted as unknown, not a confirmed failure')
                            if not cfg['auto_recovery'] or not cfg['auto_restart']:self.stop.set()
                        if refill.enabled and not is_refill_fhd(rect):
                            # Defer only refill; do not block the original auto-restart logic.
                            refill.interrupt()
                        if is_refill_fhd(rect) and refill.ready(s,active,now,confirmed_catch=confirmed_catch) and not self.stop.is_set():
                            self.post('stats',(self.success,self.fail,self.unknown,int(now-self.started)))
                            refill_ok=self.refill_bait(cap,h,rect,vision)
                            if self.stop.is_set():break
                            last_wait=time.monotonic();last_start=last_wait;sent_start=False
                            refill.finished(last_wait)
                            if refill_ok:
                                self.post('status','IDLE | Refill sequence completed')
                            else:
                                refill_clear_frames=0
                                self.post('log','Refill skipped; continuing with the next fishing round after inventory closes')
                            continue
                        if s=='idle' and not active and not (refill.due and is_refill_fhd(rect)) and cfg['start_key'] and cfg['auto_fishing'] and (not sent_start or cfg['auto_restart'] and cfg['auto_recovery']) and now-max(last_wait,last_start,self.started)>cfg['restart_delay']:
                            if not dry and not self.stop.is_set() and U.GetForegroundWindow()==h:self.keys.tap(cfg['start_key'],cfg['start_ms']/1000)
                            last_start=now;sent_start=True;self.post('log','Configured start key sent'+(' (preview)' if dry else ''))
                    if s=='mini' and action!=last_action:
                        self.post('log',f'Minigame: {action} | '+('preview' if dry else 'live'));last_action=action
                    if s!='mini':last_action=None
                    self.latest=(h,rect,r,action,time.monotonic())
                    # Count only recognized results; unrecognized results remain unknown.
                    if now-last_preview>.15:
                        if refill.enabled and not is_refill_fhd(rect):
                            self.refill_event('schedule',next='FHD required')
                        elif refill.enabled:
                            remaining=max(0,refill.target-refill.count) if refill.mode=='round' else max(0,int(refill.target*60-(now-refill.last)+.999))
                            self.refill_event('schedule',next='Waiting for idle' if refill.due or remaining==0 else f'{remaining} Rounds' if refill.mode=='round' else f'{remaining//60}m {remaining%60:02}s')
                        else:self.refill_event('schedule',next='—')
                        self.post('status',f'{s.upper()} | {action} | '+('PREVIEW ONLY' if dry else 'LIVE'))
                        self.post('stats',(self.success,self.fail,self.unknown,int(now-self.started)))
                        if cfg['debug']:
                            canvas=f.copy();cv2.rectangle(canvas,(1220,265),(1303,805),(255,180,0),2)
                            if r['bar']:cv2.rectangle(canvas,(1224,int(r['bar'][0])),(1298,int(r['bar'][1])),(0,255,0),2)
                            if r['fish'] is not None:cv2.circle(canvas,(1261,int(r['fish'])),10,(0,0,255),2)
                            cv2.putText(canvas,f'{s} {action}',(850,200),cv2.FONT_HERSHEY_SIMPLEX,.8,(255,255,255),2)
                            self.post('preview',cv2.resize(canvas,(640,360)))
                        last_preview=now
                    prev_state=s;self.stop.wait(max(0,1/cfg['fps']-(time.monotonic()-now)))
        except Exception as e:self.post('error',str(e));self.post('log',traceback.format_exc())
        finally:
            self.latest=None
            try:self.keys.release()
            except Exception as e:self.post('log',f'Input release error: {e}')
            self.post('done',None)

class App:
    def __init__(self):
        self.root=tk.Tk();self.root.title('FishingAuto V1.6');self.root.geometry('880x960');self.q=queue.Queue();self.engine=None;self.worker=None;self.cfg=DEFAULT.copy()
        try:self.cfg.update(read_config(config_path(ROOT)))
        except (OSError,ValueError):pass
        self.advanced=None;self.overlay=None;self.overlay_failed=False
        self.vars={};body=ttk.Frame(self.root,padding=14);body.pack(fill='both',expand=True)
        ttk.Label(body,text='FishingAuto  /  FiveM',font=('Segoe UI',22,'bold')).pack(anchor='w')
        self.status=tk.StringVar(value='READY — F8 start/pause, F9 stop');ttk.Label(body,textvariable=self.status).pack(anchor='w',pady=7)
        self.stats=tk.StringVar(value='Success 0  |  Failed 0  |  Unknown 0  |  0s');ttk.Label(body,textvariable=self.stats,font=('Segoe UI',13)).pack(anchor='w')
        opts=ttk.LabelFrame(body,text='Settings',padding=8);opts.pack(fill='x',pady=8)
        for i,(key,label) in enumerate([('auto_fishing','Auto Fishing'),('auto_minigame','Auto Minigame'),('auto_restart','Auto Restart'),('auto_recovery','Auto Recovery'),('debug','Debug View'),('dry_run','Preview only (no input)')]):
            v=tk.BooleanVar(value=self.cfg[key]);self.vars[key]=v;ttk.Checkbutton(opts,text=label,variable=v).grid(row=i//3,column=i%3,sticky='w',padx=5)
        for i,(key,label) in enumerate([('window','Window title contains'),('start_key','Start key (blank = manual first cast)'),('minigame_control','Minigame input (hook always LMB)'),('restart_delay','Restart delay (sec)'),('timeout','Timeout (sec)'),('deadband','Deadband (px)'),('prediction','Prediction (sec)'),('fps','Target FPS')]):
            v=tk.StringVar(value=str(self.cfg[key]));self.vars[key]=v;ttk.Label(opts,text=label).grid(row=i+2,column=0,sticky='w');(ttk.Combobox(opts,textvariable=v,values=('LMB','SPACE'),state='readonly',width=20) if key=='minigame_control' else ttk.Entry(opts,textvariable=v,width=22)).grid(row=i+2,column=1,columnspan=2,sticky='ew')
        for key,label in ADVANCED:
            self.vars[key]=tk.StringVar(value=str(self.cfg[key]))
        buttons=ttk.Frame(body);buttons.pack(fill='x');ttk.Button(buttons,text='Start LIVE',command=self.start_live).pack(side='left');ttk.Button(buttons,text='Start selected / F8',command=self.toggle).pack(side='left',padx=5);ttk.Button(buttons,text='Stop (F9)',command=self.stop).pack(side='left',padx=6);ttk.Button(buttons,text='Save settings',command=self.save).pack(side='left');ttk.Button(buttons,text='Advanced settings',command=self.open_advanced).pack(side='left',padx=5)
        overlay_opts=ttk.LabelFrame(body,text='Live detection / Game overlay',padding=6);overlay_opts.pack(fill='x',pady=5)
        for i,(key,label) in enumerate([('show_overlay','Show overlay'),('overlay_tube','Tube'),('overlay_bar','Control bar'),('overlay_fish','Fish marker'),('overlay_deadband','Deadband'),('overlay_status','Status text')]):
            v=tk.BooleanVar(value=self.cfg[key]);self.vars[key]=v;ttk.Checkbutton(overlay_opts,text=label,variable=v).grid(row=i//3,column=i%3,sticky='w',padx=5)
        self.detection=tk.StringVar(value='Fish: --  |  Bar: --  |  State: READY');ttk.Label(overlay_opts,textvariable=self.detection).grid(row=2,column=0,columnspan=3,sticky='w',pady=3)
        self.overlay_state=tk.StringVar(value='Overlay: standby');ttk.Label(overlay_opts,textvariable=self.overlay_state).grid(row=3,column=0,columnspan=3,sticky='w')
        self.preview=ttk.Label(body,text='Debug preview appears when FiveM is focused');self.preview.pack(pady=8)
        self.log=tk.Text(body,height=6,wrap='word');self.log.pack(fill='both',expand=True);self.old={119:False,120:False};self.root.after(40,self.poll);self.root.protocol('WM_DELETE_WINDOW',self.close)
    def open_advanced(self):
        if self.advanced and self.advanced.winfo_exists():self.advanced.lift();return
        w=tk.Toplevel(self.root);self.advanced=w;w.title('Advanced settings');w.resizable(False,False)
        frame=ttk.Frame(w,padding=14);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Stop (F9) before changing settings.').grid(row=0,column=0,columnspan=3,sticky='w',pady=5)
        for i,(key,label) in enumerate(ADVANCED,1):
            lo,hi=RANGES[key];ttk.Label(frame,text=label).grid(row=i,column=0,sticky='w',pady=3)
            ttk.Entry(frame,textvariable=self.vars[key],width=12).grid(row=i,column=1,padx=8)
            ttk.Label(frame,text=f'{lo} – {hi}').grid(row=i,column=2,sticky='w')
        ttk.Label(frame,text='Bar match is a combined score (0–2); other matches are 0–1.').grid(row=len(ADVANCED)+1,column=0,columnspan=3,sticky='w',pady=6)
        ttk.Button(frame,text='Restore advanced defaults',command=self.reset_advanced).grid(row=len(ADVANCED)+2,column=0,sticky='w')
        ttk.Button(frame,text='Save settings',command=self.save).grid(row=len(ADVANCED)+2,column=1,columnspan=2,sticky='e')
        ttk.Button(frame,text='Close',command=w.destroy).grid(row=len(ADVANCED)+3,column=2,sticky='e',pady=5)
    def reset_advanced(self):
        for key,_ in ADVANCED:self.vars[key].set(str(DEFAULT[key]))
    def save(self):
        try:
            candidate=validate({k:v.get() for k,v in self.vars.items()})
            atomic_json(config_path(ROOT),candidate);self.cfg=candidate;self.write('Settings saved (applies on next start)');return True
        except Exception as e:
            self.write(f'Invalid settings: {e}')
            from tkinter import messagebox
            messagebox.showerror('Invalid settings',str(e),parent=self.advanced if self.advanced and self.advanced.winfo_exists() else self.root)
            return False
    def write(self,s):
        line=time.strftime('%H:%M:%S ')+s+'\n';self.log.insert('end',line);self.log.see('end')
        try:
            with (ROOT/'diagnostic.log').open('a',encoding='utf-8') as f:f.write(line)
        except OSError:pass
    def start_live(self):
        if self.worker and self.worker.is_alive():
            self.write('Stop with F9 before changing mode');return
        self.vars['dry_run'].set(False);self.toggle()
    def toggle(self):
        if self.worker and self.worker.is_alive():self.stop();return
        if not self.save():return
        self.engine=Engine(self.cfg.copy(),self.q);self.worker=threading.Thread(target=self.engine.run,daemon=True);self.overlay_failed=False;self.worker.start();self.write('Started: focus the game');
    def stop(self):
        if self.engine:self.engine.stop.set()
        if self.overlay:self.overlay.hide()
    def overlay_error(self,msg):
        self.overlay_failed=True
        if self.overlay:self.overlay.hide()
        if self.engine:self.engine.overlay_live=False
        self.overlay_state.set('Overlay unavailable: '+msg);self.write(msg)
    def update_overlay(self):
        sample=self.engine.latest if self.engine and self.worker and self.worker.is_alive() and not self.engine.stop.is_set() else None
        if sample and (U.GetForegroundWindow()!=sample[0] or time.monotonic()-sample[4]>.4):sample=None
        if not sample:
            self.detection.set('Fish: --  |  Bar: --  |  State: waiting for live frame')
            if self.overlay:self.overlay.hide()
            if self.engine:self.engine.overlay_live=False
            if not self.overlay_failed:self.overlay_state.set('Overlay: standby')
            return
        h,rect,r,action,stamp=sample
        fish=r['fish'];bar=r['bar'];ftext='--' if fish is None else f'{fish:.1f}px';btext='--' if bar is None else f'{bar[0]}–{bar[1]}px'
        err='--' if fish is None or bar is None else f'{sum(bar)/2-fish:+.1f}px'
        self.detection.set(f"Fish: {ftext} | Bar: {btext} | Error: {err} | {r['state'].upper()} | {action}")
        opts={k:self.vars[k].get() for k in ('show_overlay','overlay_tube','overlay_bar','overlay_fish','overlay_deadband','overlay_status')}
        if self.overlay_failed:return
        if not opts['show_overlay'] or r['state']!='mini':
            if self.overlay:self.overlay.hide()
            self.engine.overlay_live=False
            self.overlay_state.set('Overlay: off' if not opts['show_overlay'] else 'Overlay: waiting for minigame');return
        try:
            if not self.overlay:self.overlay=GameOverlay(self.root,U)
            if U.GetForegroundWindow()!=h:return
            self.engine.overlay_live=True
            self.overlay.draw(rect,r,r.get('control_deadband',self.engine.cfg['deadband']),action,opts);self.overlay_state.set('Overlay: active / click-through')
        except Exception as e:self.overlay_error(str(e))
    def poll(self):
        for key,fn in [(121,self.toggle)]:
            pressed=bool(U.GetAsyncKeyState(key)&0x8000)
            if pressed and not self.old[key]:fn()
            self.old[key]=pressed
        try:
            while True:
                k,v=self.q.get_nowait()
                if k=='status':self.status.set(v)
                elif k=='stats':
                    s,f,u,t=v;self.stats.set(f'Success {s}  |  Failed {f}  |  Unknown {u}  |  {t}s')
                elif k=='refill_event':self.refill_panel.event(v)
                elif k=='log':self.write(v)
                elif k=='error':self.write('ERROR: '+v);self.status.set('ERROR: '+v)
                elif k=='preview':
                    self.preview.set_frame(Image.fromarray(cv2.cvtColor(v,cv2.COLOR_BGR2RGB)))
                elif k=='overlay_error':self.overlay_error(v)
                elif k=='done':
                    if not self.status.get().startswith('ERROR:'):self.status.set('STOPPED')
                    self.write('Stopped; release attempted')
        except queue.Empty:pass
        self.update_overlay()
        self.poll_after=self.root.after(33,self.poll)
    def close(self):
        self.stop()
        if self.worker:self.worker.join(timeout=1)
        if self.engine:
            try:self.engine.keys.release()
            except Exception as e:self.write(f'Input release error: {e}')
        if self.overlay:self.overlay.destroy()
        self.root.destroy()
from hybrid_ui import install
install(App, ROOT)
if __name__=='__main__':App().root.mainloop()
