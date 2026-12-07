"""Single bounded log store, rotated disk file, redaction and thread-safe records."""
from collections import deque
from datetime import datetime
import logging,logging.handlers,threading,time,re
from pathlib import Path
LEVELS=("DEBUG","INFO","SUCCESS","WARNING","ERROR","CRITICAL")
SOURCES=("System","Application","Configuration","Fishing","Detection","Refill","Trunk","Keyboard Input","Mouse Input","Focus","Test","Diagnostics","Update","Error")
def sanitize(message):
    s=str(message)
    s=re.sub(r"(?i)FA-[A-F0-9]{48}","[REDACTED KEY]",s)
    s=re.sub(r"(?i)(authorization\\s*[:=]\\s*(?:bearer\\s+)?|(?:token|password|secret|api[_-]?key)\\s*[:=]\\s*)[^\\s,;]+",r"\1[REDACTED]",s)
    return s[:12000]
def classify(message):
    u=message.upper()
    level="CRITICAL" if "CRITICAL" in u else "ERROR" if any(x in u for x in ("ERROR","TRACEBACK","FAIL","DENIED")) else "WARNING" if "WARN" in u else "SUCCESS" if any(x in u for x in ("VERIFIED","COMPLETED","SAVED","SUCCESS")) else "INFO"
    source=next((v for k,v in (("INPUT L","Keyboard Input"),("INPUT ESC","Keyboard Input"),("FOCUS","Focus"),("TRUNK","Trunk"),("REFILL","Refill"),("OVERLAY","Detection"),("SETTINGS","Configuration"),("TEST","Test"),("UPDATE","Update"),("TRACEBACK","Error")) if k in u),"Fishing")
    return level,source
class LogStore:
    def __init__(self,path,limit=2000):
        self.records=deque(maxlen=limit);self.lock=threading.RLock();self.revision=0;self.last=None;self.last_time=0;self.warnings=0;self.errors=0
        self.handler=None
        try:
            path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
            self.handler=logging.handlers.RotatingFileHandler(path,maxBytes=2*1024*1024,backupCount=3,encoding="utf-8")
            self.handler.setFormatter(logging.Formatter("%(message)s"))
        except OSError:pass
    def add(self,message,source=None,level=None):
        s=sanitize(message)
        if s.startswith("Refill: "):s=s[8:];source=source or "Refill"
        inferred,origin=classify(s);source=source or origin;level=level or inferred
        if level not in LEVELS:level="INFO"
        if source not in SOURCES:source="Application"
        with self.lock:
            identity=(level,s);now=time.monotonic()
            if identity==self.last and now-self.last_time<.75:return
            self.last=identity;self.last_time=now
            record=(datetime.now().strftime("%Y-%m-%d %H:%M:%S"),level,source,s)
            self.records.append(record);self.revision+=1
            self.warnings+=level=="WARNING";self.errors+=level in ("ERROR","CRITICAL")
            if self.handler:self.handler.emit(logging.LogRecord("FishingAuto",logging.INFO,"",0,format_record(record),(),None))
    def snapshot(self):
        with self.lock:return self.revision,list(self.records),self.warnings,self.errors
    def clear(self):
        with self.lock:self.records.clear();self.revision+=1;self.last=None;self.warnings=0;self.errors=0
    def close(self):
        with self.lock:
            if self.handler:self.handler.close();self.handler=None
def format_record(r):
    return f"{r[0]} [{r[1]}] [{r[2]}] {r[3]}"
