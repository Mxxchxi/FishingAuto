"""Persistent frozen-app data, separate from executable and bundled assets."""
import os,sys,json,shutil,tempfile
from pathlib import Path
from versioning import version_key
def data_dir():
    return Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"FishingAuto"
def config_path(source_root):
    return data_dir()/"config"/"config.json" if getattr(sys,"frozen",False) else Path(source_root)/"config.json"
def read_config(path):
    obj=json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(obj,dict):raise ValueError("Config must be an object")
    return obj
def atomic_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".config-",suffix=".tmp",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(value,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def migrate_config(executable_dir,home=None):
    from settings import validate
    home=Path(home) if home is not None else Path(os.environ.get("LOCALAPPDATA",str(Path.home())))
    dest=home/"FishingAuto"/"config"/"config.json"
    if dest.exists():
        validate(read_config(dest));return dest
    old=home/"FishingAutoLicensed"/"user"
    candidates=[Path(executable_dir)/"config.json"]
    if old.is_dir():
        versions=[]
        for d in old.iterdir():
            if not d.is_dir():continue
            try:versions.append((version_key(d.name),d))
            except ValueError:continue
        candidates.extend(d/"FishingAuto"/"config.json" for _,d in sorted(versions,reverse=True))
    for source in candidates:
        if not source.is_file():continue
        original=read_config(source)
        validate(original) # never overwrite unreadable or invalid user data
        dest.parent.mkdir(parents=True,exist_ok=True)
        backup=dest.parent/"pre-v1.13-config.json"
        if not backup.exists():shutil.copyfile(source,backup)
        atomic_json(dest,original)
        return dest
    return dest
