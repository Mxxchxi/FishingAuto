"""Shared defaults and validated numeric settings."""
import math
REFILL_METHODS=('PyAutoGUI','Virtual Key','Scan Code','keybd_event','PyDirectInput','pynput')
DEFAULT={'window':'FiveM','auto_fishing':True,'auto_minigame':True,'auto_restart':True,'auto_recovery':True,'debug':True,'start_key':'','minigame_control':'LMB','restart_delay':12.0,'timeout':25.0,'deadband':12.0,'prediction':0.10,'fps':30,'dry_run':True,
'show_overlay':True,'overlay_tube':True,'overlay_bar':True,'overlay_fish':True,'overlay_deadband':False,'overlay_status':True,
'hook_ms':100,'start_ms':100,'bite_rearm':1.0,'result_timeout':8.0,'velocity_smoothing':0.65,'velocity_limit':1000.0,
'mini_threshold':.80,'bite_threshold':.72,'success_threshold':.72,'failure_threshold':.80,'wait_threshold':.77,'wait_cancel_threshold':.83,'bar_threshold':.93,'fish_threshold':.75,'control_strength':1.0,'distance_response':1.0,'auto_refill_bait':False,'refill_mode':'time','refill_rounds':5,'refill_minutes':30,'refill_random':20,'refill_input_method':'Scan Code','refill_hold_ms':30,'refill_focus_delay_ms':1000}
RANGES={'restart_delay':(.5,600),'timeout':(1,600),'deadband':(0,200),'prediction':(0,1.5),'fps':(5,240),'hook_ms':(10,500),'start_ms':(10,500),'bite_rearm':(.1,10),'result_timeout':(.5,60),'velocity_smoothing':(0,.99),'velocity_limit':(100,5000),**{k:(.1,1.0) for k in ('mini_threshold','bite_threshold','success_threshold','failure_threshold','wait_threshold','wait_cancel_threshold')},'bar_threshold':(.2,2.0),'fish_threshold':(.1,1.0),'control_strength':(.1,3.0),'distance_response':(0.0,2.0),'refill_rounds':(1,1000),'refill_minutes':(1,120),'refill_random':(0,1000),'refill_hold_ms':(10,1000),'refill_focus_delay_ms':(250,3000)}
ADVANCED=[('hook_ms','Hook duration (ms)'),('start_ms','Start duration (ms)'),('bite_rearm','Bite rearm (sec)'),('result_timeout','Result timeout (sec)'),('velocity_smoothing','Velocity smoothing'),('velocity_limit','Velocity limit (px/s)'),('mini_threshold','Minigame match'),('bite_threshold','Bite match'),('success_threshold','Success match'),('failure_threshold','Failure match'),('wait_threshold','Waiting match'),('wait_cancel_threshold','Wait cancel match'),('bar_threshold','Bar combined match'),('fish_threshold','Fish Threshold'),('control_strength','Control Strength'),('distance_response','Distance Response')]
def validate(values):
    result=DEFAULT.copy()
    for k,default in DEFAULT.items():
        if k not in values:continue
        result[k]=type(default)(values[k])
    for k,(lo,hi) in RANGES.items():
        n=result[k]
        if not math.isfinite(n) or not lo<=n<=hi:raise ValueError(f'{k}: enter {lo} to {hi}')
    if not result['window'].strip():raise ValueError('Window title cannot be empty')
    key=result['start_key'].strip().upper();result['start_key']=key
    if result['minigame_control'] not in ('LMB','SPACE'):raise ValueError('Minigame input must be LMB or SPACE')
    if key and not (key in ('SPACE','LMB') or len(key)==1 and key.isascii() and key.isalnum()):raise ValueError('Start key: single A-Z/0-9, LMB or SPACE')
    if result['refill_mode'] not in ('round','time'):raise ValueError('refill_mode: choose round or time')
    if result['refill_input_method'] not in REFILL_METHODS:raise ValueError('refill_input_method: choose a supported method')
    return result
