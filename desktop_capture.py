"""Desktop screen reader using GDI SRCCOPY, without CAPTUREBLT."""
import ctypes as C
from ctypes import wintypes as W
import numpy as np
from adaptive_display import physical_pixels

SRCCOPY=0x00CC0020
class BitmapInfoHeader(C.Structure):
    _fields_=[("biSize",W.DWORD),("biWidth",W.LONG),("biHeight",W.LONG),
              ("biPlanes",W.WORD),("biBitCount",W.WORD),("biCompression",W.DWORD),
              ("biSizeImage",W.DWORD),("biXPelsPerMeter",W.LONG),("biYPelsPerMeter",W.LONG),
              ("biClrUsed",W.DWORD),("biClrImportant",W.DWORD)]
class BitmapInfo(C.Structure):
    _fields_=[("bmiHeader",BitmapInfoHeader),("bmiColors",W.DWORD*3)]
def _api(dll,name,restype,args):
    f=getattr(dll,name);f.restype=restype;f.argtypes=args
class DesktopCapture:
    def __init__(self):
        self.u=C.WinDLL("user32",use_last_error=True)
        self.g=C.WinDLL("gdi32",use_last_error=True)
        H=W.HANDLE
        _api(self.u,"GetDC",H,[W.HWND])
        _api(self.u,"ReleaseDC",C.c_int,[W.HWND,H])
        _api(self.g,"CreateCompatibleDC",H,[H])
        _api(self.g,"DeleteDC",W.BOOL,[H])
        _api(self.g,"CreateDIBSection",H,[H,C.POINTER(BitmapInfo),W.UINT,C.POINTER(C.c_void_p),H,W.DWORD])
        _api(self.g,"SelectObject",H,[H,H])
        _api(self.g,"DeleteObject",W.BOOL,[H])
        _api(self.g,"BitBlt",W.BOOL,[H,C.c_int,C.c_int,C.c_int,C.c_int,H,C.c_int,C.c_int,W.DWORD])
        _api(self.g,"GdiFlush",W.BOOL,[])
        self.src=None;self.mem=None;self.bitmap=None;self.old=None;self.bits=None;self.size=None
    def __enter__(self):
        self.src=self.u.GetDC(None)
        if not self.src:raise RuntimeError("GetDC failed")
        self.mem=self.g.CreateCompatibleDC(self.src)
        if not self.mem:
            self.u.ReleaseDC(None,self.src);self.src=None
            raise RuntimeError("CreateCompatibleDC failed")
        return self
    def _free_bitmap(self):
        if self.bitmap:
            if self.old:self.g.SelectObject(self.mem,self.old)
            self.g.DeleteObject(self.bitmap)
        self.bitmap=None;self.old=None;self.bits=None;self.size=None
    def _allocate(self,w,h):
        self._free_bitmap()
        info=BitmapInfo()
        info.bmiHeader.biSize=C.sizeof(BitmapInfoHeader)
        info.bmiHeader.biWidth=w;info.bmiHeader.biHeight=-h
        info.bmiHeader.biPlanes=1;info.bmiHeader.biBitCount=32
        bits=C.c_void_p()
        self.bitmap=self.g.CreateDIBSection(self.mem,C.byref(info),0,C.byref(bits),None,0)
        if not self.bitmap or not bits.value:
            self._free_bitmap();raise RuntimeError("CreateDIBSection failed")
        self.old=self.g.SelectObject(self.mem,self.bitmap)
        if not self.old or self.old==C.c_void_p(-1).value:
            self.old=None;self._free_bitmap();raise RuntimeError("SelectObject failed")
        self.bits=bits.value;self.size=(w,h)
    def grab(self,rect):
        with physical_pixels():return self._grab_physical(rect)
    def _grab_physical(self,rect):
        w,h=int(rect["width"]),int(rect["height"])
        if w<1 or h<1:raise ValueError("Invalid capture region")
        if self.size!=(w,h):self._allocate(w,h)
        if not self.g.BitBlt(self.mem,0,0,w,h,self.src,int(rect["left"]),int(rect["top"]),SRCCOPY):
            raise RuntimeError("BitBlt SRCCOPY failed")
        if not self.g.GdiFlush():raise RuntimeError("GdiFlush failed")
        return np.ctypeslib.as_array((C.c_ubyte*(w*h*4)).from_address(self.bits)).reshape(h,w,4).copy()
    def __exit__(self,*exc):
        self._free_bitmap()
        if self.mem:self.g.DeleteDC(self.mem);self.mem=None
        if self.src:self.u.ReleaseDC(None,self.src);self.src=None
