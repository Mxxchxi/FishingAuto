"""Licensed Windows GUI executable entry. Verification cannot launch the engine."""
import ctypes,os,sys,traceback,shutil,subprocess
from pathlib import Path
def run():
    from app_storage import data_dir,migrate_config
    from release_version import VERSION
    if "--verify-install" in sys.argv:
        from detector import load_templates
        from bait_refill import RefillVision
        import pyautogui,pydirectinput,pynput.keyboard
        assert len(load_templates())==12
        RefillVision()
        return 0
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    if "--wait-parent" in sys.argv:
        i=sys.argv.index("--wait-parent");pid=int(sys.argv[i+1])
        kernel.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];kernel.OpenProcess.restype=ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint32];kernel.WaitForSingleObject.restype=ctypes.c_uint32
        kernel.CloseHandle.argtypes=[ctypes.c_void_p]
        parent=kernel.OpenProcess(0x00100000,False,pid)
        if parent:
            try:
                if kernel.WaitForSingleObject(parent,30000)!=0:raise RuntimeError("Previous program did not close; launch the new version manually")
            finally:kernel.CloseHandle(parent)
    kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p];kernel.CreateMutexW.restype=ctypes.c_void_p
    kernel.CloseHandle.argtypes=[ctypes.c_void_p]
    handle=kernel.CreateMutexW(None,False,"Local\\FishingAuto.User.Application")
    if not handle:raise OSError("Cannot create application lock")
    if ctypes.get_last_error()==183:
        kernel.CloseHandle(handle);raise RuntimeError("FishingAuto is already running")
    try:
        home=data_dir();home.mkdir(parents=True,exist_ok=True)
        directory=Path(sys.executable).resolve().parent
        migrate_config(directory)
        if "FISHINGAUTO_KEY_FILE" not in os.environ:
            key=home/"key.txt";legacy=directory/"key.txt"
            if not key.exists() and legacy.is_file():shutil.copyfile(legacy,key)
            os.environ["FISHINGAUTO_KEY_FILE"]=str(key)
        from updater import newer_installed_executable
        newer=newer_installed_executable(VERSION,sys.executable,home/"versions")
        if newer:
            subprocess.Popen([str(newer),"--wait-parent",str(os.getpid())],cwd=newer.parent)
            return 0
        from main import App
        from license_client import launch
        launch(App)
        return 0
    finally:kernel.CloseHandle(handle)
if __name__=="__main__":
    try:sys.exit(run())
    except Exception as exc:
        from app_storage import data_dir
        from app_logging import sanitize
        try:
            path=data_dir()/"logs"/"startup-error.log";path.parent.mkdir(parents=True,exist_ok=True);path.write_text(sanitize(traceback.format_exc()),encoding="utf-8")
        except OSError:pass
        ctypes.windll.user32.MessageBoxW(None,sanitize(exc),"FishingAuto — startup error",0x10)
        sys.exit(1)
