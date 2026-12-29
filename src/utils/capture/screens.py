# utils/capture/screens.py
#
# 29.12.2026 (2.5): the screens that can be recorded, in the same order that ddagrab counts them (output_idx), so the
# recording page can offer them by picture and size instead of by number. Windows is asked directly through DXGI: ddagrab
# opens output N of the first graphics adapter, and that order is not the order of the Windows display settings.
import ctypes
import subprocess
import uuid
from typing import Any, Dict, List, Optional

PICTURE_WIDTH = 360
TIMEOUT_SECONDS = 10
_FACTORY_IID = uuid.UUID("770aae78-f26f-4dba-a829-253c83d1b387").bytes_le   # IDXGIFactory1


class _Rect(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class _OutputDesc(ctypes.Structure):
    _fields_ = [("name", ctypes.c_wchar * 32), ("rect", _Rect), ("attached", ctypes.c_int), ("rotation", ctypes.c_uint), ("monitor", ctypes.c_void_p)]


class _DevMode(ctypes.Structure):   # DEVMODEW, the display variant
    _fields_ = [("device", ctypes.c_wchar * 32), ("spec", ctypes.c_ushort), ("driver", ctypes.c_ushort), ("size", ctypes.c_ushort),
                ("extra", ctypes.c_ushort), ("fields", ctypes.c_ulong), ("x", ctypes.c_long), ("y", ctypes.c_long),
                ("orientation", ctypes.c_ulong), ("fixed_output", ctypes.c_ulong), ("color", ctypes.c_short), ("duplex", ctypes.c_short),
                ("y_resolution", ctypes.c_short), ("tt_option", ctypes.c_short), ("collate", ctypes.c_short), ("form", ctypes.c_wchar * 32),
                ("log_pixels", ctypes.c_ushort), ("bits", ctypes.c_ulong), ("width", ctypes.c_ulong), ("height", ctypes.c_ulong),
                ("flags", ctypes.c_ulong), ("frequency", ctypes.c_ulong), ("rest", ctypes.c_ulong * 8)]


def _call(obj: ctypes.c_void_p, index: int, *args: Any) -> int:
    """COM method number `index` of the object."""
    table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    kinds = [ctypes.c_void_p] + [ctypes.c_uint if isinstance(a, int) else ctypes.c_void_p for a in args]
    return int(ctypes.WINFUNCTYPE(ctypes.c_long, *kinds)(table[index])(obj, *args))


def _current_mode(device: str) -> Optional[_DevMode]:
    mode = _DevMode()
    mode.size = ctypes.sizeof(_DevMode)
    return mode if ctypes.windll.user32.EnumDisplaySettingsW(device, -1, ctypes.byref(mode)) else None


def list_screens() -> List[Dict[str, Any]]:
    """[{index, primary, width, height, hz}] in ddagrab's order. Empty when Windows does not answer (the number still works)."""
    screens: List[Dict[str, Any]] = []
    factory, adapter = ctypes.c_void_p(), ctypes.c_void_p()
    try:
        if ctypes.windll.dxgi.CreateDXGIFactory1(_FACTORY_IID, ctypes.byref(factory)) != 0:
            return screens
        if _call(factory, 12, 0, ctypes.byref(adapter)) == 0:          # EnumAdapters1
            for index in range(8):
                output, desc = ctypes.c_void_p(), _OutputDesc()
                if _call(adapter, 7, index, ctypes.byref(output)) != 0:   # EnumOutputs
                    break
                if _call(output, 7, ctypes.byref(desc)) == 0:             # GetDesc
                    mode = _current_mode(desc.name)
                    screens.append({"index": index, "primary": desc.rect.left == 0 and desc.rect.top == 0,
                                    "width": mode.width if mode else desc.rect.right - desc.rect.left,
                                    "height": mode.height if mode else desc.rect.bottom - desc.rect.top,
                                    "hz": mode.frequency if mode else 0})
                _call(output, 2)                                          # Release
    except (OSError, AttributeError, ValueError):
        return screens
    finally:
        for obj in (adapter, factory):
            if obj:
                _call(obj, 2)
    return screens


def picture(ffmpeg_exe: str, index: int, creationflags: int = 0) -> Optional[bytes]:
    """One small JPEG of the screen, taken the same way the recording takes it. None when the screen cannot be opened."""
    cmd = [ffmpeg_exe, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", f"ddagrab=output_idx={int(index)}:framerate=30:draw_mouse=0",
           "-frames:v", "1", "-vf", f"hwdownload,format=bgra,scale={PICTURE_WIDTH}:-2,format=yuvj420p", "-f", "mjpeg", "pipe:1"]
    try:
        done = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=TIMEOUT_SECONDS, creationflags=creationflags)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 and done.stdout else None
