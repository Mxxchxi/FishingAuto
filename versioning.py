"""Numeric comparison across the old and new public version formats."""
import re
def version_key(value):
    m=re.fullmatch(r"[vV]?(\d+)\.(\d+)(?:\.(\d+))?",str(value))
    if not m:raise ValueError("Unsupported version: "+str(value))
    return tuple(int(x or 0) for x in m.groups())
def release_tag(value):
    if not re.fullmatch(r"1\.\d{2,}",str(value)):raise ValueError("New releases require 1.xx")
    return "v"+value
def select_release(releases,current):
    candidates=[]
    for r in releases:
        try:
            if r.get("draft"):continue
            tag=r["tag_name"];v=version_key(tag)
            if v<=version_key(current):continue
            if not re.fullmatch(r"v1\.\d{2,}",tag):continue
            names={x["name"] for x in r["assets"]}
            if {"FishingAuto_V"+tag[1:]+".zip","SHA256SUMS.txt"}<=names:candidates.append((v,r))
        except (ValueError,KeyError,TypeError):continue
    return max(candidates,key=lambda x:x[0])[1] if candidates else None
