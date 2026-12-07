"""Trusted GitHub release updater, independent of game input and license checks.
Only validated newer public version names, fixed repository URLs and verified ZIPs
are accepted. Versions are installed side by side, never over a running EXE.
"""
import hashlib,json,os,re,shutil,stat,subprocess,tempfile,urllib.request,zipfile
from pathlib import Path,PurePosixPath
from versioning import select_release,release_tag,version_key
REPO="Mxxchxi/FishingAuto"
MAX_DOWNLOAD=512*1024*1024
MAX_UNPACK=1024*1024*1024
def request(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"FishingAuto-Desktop","Accept":"application/vnd.github+json"}),timeout=30)
def check_release(current):
    with request("https://api.github.com/repos/"+REPO+"/releases?per_page=100") as response:
        data=json.loads(response.read(8*1024*1024+1))
    if not isinstance(data,list):raise ValueError("Unexpected release response")
    return select_release(data,current)
def package_name(version):
    release_tag(version)
    return "FishingAuto_V"+version+".zip"
def manifest_digest(content,name):
    lines=[]
    for line in content.decode("utf-8-sig").splitlines():
        m=re.fullmatch(r"([a-fA-F0-9]{64})\s+\*?"+re.escape(name),line.strip())
        if m:lines.append(m[1].lower())
    if len(lines)!=1:raise ValueError("Invalid release checksum manifest")
    return lines[0]
def hash_file(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
def download(url,path,limit):
    count=0
    with request(url) as response,open(path,"xb") as f:
        while True:
            b=response.read(1024*1024)
            if not b:break
            count+=len(b)
            if count>limit:raise ValueError("Update download exceeds limit")
            f.write(b)
def safe_extract(zip_path,stage,version):
    prefix="FishingAuto_V"+version
    with zipfile.ZipFile(zip_path) as z:
        infos=z.infolist()
        if len(infos)>15000 or sum(x.file_size for x in infos)>MAX_UNPACK:raise ValueError("Update archive exceeds limits")
        seen=set()
        for info in infos:
            # ZipInfo normalizes platform separators and may truncate NULs.
            # Validate the original central-directory name before normalization.
            raw=info.orig_filename
            if "\\" in raw or "\x00" in raw:raise ValueError("Unsafe raw update archive member")
            p=PurePosixPath(raw)
            if p.is_absolute() or not p.parts or p.parts[0]!=prefix or any(part in (".","..") or part.endswith((".", " ")) or ":" in part or "\\" in part or part.split(".")[0].upper() in ("CON","PRN","AUX","NUL","COM1","COM2","COM3","COM4","COM5","COM6","COM7","COM8","COM9","LPT1","LPT2","LPT3","LPT4","LPT5","LPT6","LPT7","LPT8","LPT9") for part in p.parts):raise ValueError("Unsafe update archive member")
            key=str(p).casefold()
            if key in seen or stat.S_ISLNK(info.external_attr>>16):raise ValueError("Duplicate or link in update archive")
            seen.add(key)
        for info in infos:
            path=stage.joinpath(*PurePosixPath(info.filename).parts)
            if info.is_dir():path.mkdir(parents=True,exist_ok=True)
            else:
                path.parent.mkdir(parents=True,exist_ok=True)
                with z.open(info) as src,path.open("xb") as dest:shutil.copyfileobj(src,dest,1024*1024)
    app=stage/prefix
    if (app/"VERSION.txt").read_text(encoding="ascii").strip()!=version:raise ValueError("Update version mismatch")
    if not (app/"FishingAuto.exe").is_file() or not (app/"_internal"/"assets"/"SHA256SUMS.json").is_file():raise ValueError("Incomplete executable package")
    return app
def install_package(zip_path,expected,version,versions,probe=True):
    if hash_file(zip_path)!=expected:raise ValueError("Update checksum mismatch")
    versions=Path(versions);versions.mkdir(parents=True,exist_ok=True)
    dest=versions/release_tag(version)
    if dest.exists():raise FileExistsError("Version already exists; original files were not overwritten")
    with tempfile.TemporaryDirectory(prefix=".update-",dir=versions) as tmp:
        app=safe_extract(zip_path,Path(tmp),version)
        if probe:
            subprocess.run([str(app/"FishingAuto.exe"),"--verify-install"],cwd=app,check=True,timeout=60,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        os.rename(app,dest)
    return dest/"FishingAuto.exe"
def newer_installed_executable(current, executable, versions):
    versions=Path(versions).resolve()
    if Path(executable).resolve().is_relative_to(versions) or not versions.is_dir():
        return None
    candidates=[]
    for directory in versions.iterdir():
        version=directory.name[1:]
        try:
            if directory.name!=release_tag(version) or version_key(version)<=version_key(current):
                continue
            if directory.resolve().parent!=versions:
                continue
            if (directory/"VERSION.txt").read_text(encoding="ascii").strip()!=version:
                continue
            binary=directory/"FishingAuto.exe"
            if binary.resolve().parent==directory.resolve() and binary.is_file() and (directory/"_internal"/"assets"/"SHA256SUMS.json").is_file():
                candidates.append((version_key(version),binary))
        except (OSError,ValueError):
            continue
    return max(candidates,key=lambda entry:entry[0])[1] if candidates else None

def install_release(release,current,versions):
    tag=release["tag_name"];version=tag[1:]
    if release_tag(version)!=tag or version_key(version)<=version_key(current):raise ValueError("Not a newer supported release")
    asset=package_name(version)
    base=f"https://github.com/{REPO}/releases/download/{tag}/"
    with tempfile.TemporaryDirectory(prefix="FishingAuto-download-") as tmp:
        tmp=Path(tmp);archive=tmp/asset;manifest=tmp/"SHA256SUMS.txt"
        download(base+"SHA256SUMS.txt",manifest,65536)
        expected=manifest_digest(manifest.read_bytes(),asset)
        download(base+asset,archive,MAX_DOWNLOAD)
        return install_package(archive,expected,version,versions)
