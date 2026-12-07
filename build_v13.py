"""Build an onedir Windows x64 candidate from the regression-tested source package."""
import os,subprocess,sys,tempfile,zipfile
from pathlib import Path
from release_version import VERSION
from versioning import release_tag
from updater import hash_file, install_package
ROOT=Path(__file__).resolve().parent
if sys.platform!="win32" or sys.maxsize<=2**32:raise SystemExit("Windows x64 build environment required")
release_tag(VERSION)
out=ROOT/"dist";out.mkdir(exist_ok=True)
subprocess.check_call([sys.executable,str(ROOT/"build_v19.py")],cwd=ROOT)
with tempfile.TemporaryDirectory() as t:
    temp=Path(t)
    with zipfile.ZipFile(out/"FishingAuto.zip") as z:z.extractall(temp)
    app=temp/"FishingAuto"
    icon=ROOT/"FishingAuto.ico"
    major,minor=map(int,VERSION.split("."))
    vf=temp/"version.txt"
    vf.write_text(f"""VSVersionInfo(ffi=FixedFileInfo(filevers=({major},{minor},0,0),prodvers=({major},{minor},0,0),mask=0x3f,flags=0,OS=0x40004,fileType=0x1,subtype=0,date=(0,0)),kids=[StringFileInfo([StringTable('040904B0',[StringStruct('FileDescription','FishingAuto'),StringStruct('FileVersion','{VERSION}'),StringStruct('ProductVersion','{VERSION}'),StringStruct('ProductName','FishingAuto'),StringStruct('OriginalFilename','FishingAuto.exe')])]),VarFileInfo([VarStruct('Translation',[1033,1200])])])""",encoding="utf-8")
    dist=temp/"packed"
    subprocess.check_call([sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onedir","--windowed","--name","FishingAuto","--icon",str(icon),"--version-file",str(vf),"--distpath",str(dist),"--workpath",str(temp/"work"),"--specpath",str(temp),"--paths",str(app),"--add-data",str(app/"assets")+";assets","--hidden-import","pyautogui","--hidden-import","pydirectinput","--hidden-import","pynput.keyboard._win32","--hidden-import","pynput.mouse._win32",str(app/"desktop_entry.py")],cwd=app)
    package=dist/"FishingAuto";binary=package/"FishingAuto.exe"
    assert binary.is_file() and (package/"_internal"/"assets"/"SHA256SUMS.json").is_file()
    exe_bytes=binary.stat().st_size
    if exe_bytes>20_000_000:
        raise SystemExit(f"FishingAuto.exe exceeds 20 MB ({exe_bytes:,} bytes)")
    # The desktop app captures frames with MSS. FFmpeg is only used by the
    # separate source replay utility and is not needed in the desktop bundle.
    for library in (package/"_internal"/"cv2").glob("opencv_videoio_ffmpeg*_64.dll"):
        library.unlink()
    (package/"VERSION.txt").write_text(VERSION+"\n",encoding="ascii")
    subprocess.check_call([sys.executable,str(ROOT/"manual_capture.py"),str(app),str(package)],cwd=ROOT,timeout=180)
    guides=tuple(package/"docs"/name for lang in ("TH","EN") for name in (
        f"UserGuide_{lang}.pdf",f"QuickStart_{lang}.png"
    ))
    if any(guide.stat().st_size<=1000 for guide in guides):
        raise SystemExit("A packaged guide is incomplete")
    readme=package/"README.txt"
    readme.write_text(
        f"FishingAuto V{VERSION} for Windows x64\n"
        "Extract the entire ZIP and open FishingAuto.exe. Keep _internal with the EXE.\n"
        "A license is required. Settings are stored in %LOCALAPPDATA%\\FishingAuto.\n"
        "Future updates are offered in the app when a compatible GitHub release is available.\n"
        "User guides are in docs. Close the app before opening Rollback-V1.16.bat.\n",
        encoding="utf-8",
    )
    runtime=sorted(f for f in (package/"_internal").rglob("*") if f.is_file())
    rollback=package/"Rollback-V1.16.bat"
    launcher=(ROOT/"AutoFish.bat").read_bytes()
    argument=b'"%~1"'
    if launcher.count(argument)!=1:
        raise SystemExit("Rollback launcher argument was not found")
    rollback.write_bytes(launcher.replace(argument,b'"--rollback-v1.16"'))
    files=[binary,package/"VERSION.txt",readme,rollback,*guides,*runtime]
    target=out/f"FishingAuto_V{VERSION}.zip"
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f,Path("FishingAuto_V"+VERSION)/f.relative_to(package))
    with zipfile.ZipFile(target) as z:
        if z.testzip() is not None:
            raise SystemExit("The desktop ZIP failed its CRC check")
    digest=hash_file(target)
    installed=install_package(target,digest,VERSION,temp/"validated")
    for source in files:
        relative=source.relative_to(package)
        if hash_file(installed.parent/relative)!=hash_file(source):
            raise SystemExit(f"The extracted file differs from its build output: {relative}")
    rollback_env=dict(os.environ,LOCALAPPDATA=str(temp/"rollback-test"),FA_ROLLBACK_VERIFY="1")
    subprocess.check_call(["cmd.exe","/d","/c","Rollback-V1.16.bat"],
                          cwd=installed.parent,env=rollback_env,stdin=subprocess.DEVNULL,timeout=180)
    (out/"SHA256SUMS.txt").write_text(digest+"  "+target.name+"\n",encoding="ascii")
    print("EXE_BYTES",exe_bytes,"ZIP_BYTES",target.stat().st_size,"FILES",len(files))
    print("PACKAGE_SHA256",digest)
