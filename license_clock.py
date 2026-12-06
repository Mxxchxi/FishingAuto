"""Server-based license time; independent of wall clock changes."""
from datetime import datetime, timezone, timedelta
import math,time
ICT=timezone(timedelta(hours=7))
def parse_time(value):
    dt=datetime.fromisoformat(value.replace("Z","+00:00"))
    if dt.tzinfo is None:raise ValueError("Missing timezone")
    return dt
class LicenseClock:
    def __init__(self,monotonic=time.monotonic):
        self.now=monotonic;self.deadline=None;self.expiry=None;self.synced=False
    def sync(self,result):
        server=parse_time(result["server_time"])
        raw=result["expires_at"]
        expiry=parse_time(raw) if raw is not None else None
        self.deadline=None if expiry is None else self.now()+(expiry-server).total_seconds()
        self.expiry=expiry;self.synced=True
    def remaining(self):
        if not self.synced:raise ValueError("Not synced")
        return None if self.deadline is None else max(0,math.ceil(self.deadline-self.now()))
    def display(self):
        n=self.remaining()
        if n is None:return "LIFETIME","No expiration","#c4b5fd"
        d,r=divmod(n,86400);h,r=divmod(r,3600);m,s=divmod(r,60)
        color="#f87171" if n==0 else "#fb923c" if n<86400 else "#facc15" if n<=259200 else "#4ade80"
        return f"{d:02}d {h:02}h {m:02}m {s:02}s",self.expiry.astimezone(ICT).strftime("%d %b %Y %H:%M:%S ICT"),color
