from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import sys
from typing import Any


def ensure_dpi_awareness() -> None:
    """Enable Per-Monitor DPI Awareness V2 on Windows so coordinates are physical pixels."""
    if sys.platform != "win32":
        return
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


def _get_monitor_dpi(hmonitor: int) -> int:
    try:
        dpi_x = ctypes.c_uint(96)
        dpi_y = ctypes.c_uint(96)
        # MDT_EFFECTIVE_DPI = 0
        res = ctypes.windll.shcore.GetDpiForMonitor(hmonitor, 0, ctypes.byref(dpi_x), ctypes.byref(dpi_y))
        if res == 0 and dpi_x.value >= 72:
            return int(dpi_x.value)
    except Exception:
        pass
    return 96


def list_monitors() -> list[dict[str, Any]]:
    """Enumerate connected Windows displays in physical pixels (primary first, then left-to-right)."""
    if sys.platform != "win32":
        return [
            {
                "index": 0,
                "name": "DISPLAY1",
                "label": "Monitor 1 — 1920×1080 (Utama)",
                "left": 0,
                "top": 0,
                "right": 1920,
                "bottom": 1080,
                "work_top": 0,
                "work_bottom": 1040,
                "width": 1920,
                "height": 1080,
                "dpi": 96,
                "scale": 1.0,
                "is_primary": True,
            }
        ]

    ensure_dpi_awareness()

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", wt.LONG),
            ("top", wt.LONG),
            ("right", wt.LONG),
            ("bottom", wt.LONG),
        ]

    class MONITORINFOEXW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wt.DWORD),
            ("rcMonitor", RECT),
            ("rcWork", RECT),
            ("dwFlags", wt.DWORD),
            ("szDevice", wt.WCHAR * 32),
        ]

    raw: list[dict[str, Any]] = []

    def _callback(hmon, _hdc, _lprect, _lparam):  # noqa: ANN001
        mi = MONITORINFOEXW()
        mi.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if ctypes.windll.user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            dpi = _get_monitor_dpi(hmon)
            left = int(mi.rcMonitor.left)
            top = int(mi.rcMonitor.top)
            right = int(mi.rcMonitor.right)
            bottom = int(mi.rcMonitor.bottom)
            is_primary = bool(mi.dwFlags & 1)
            raw.append(
                {
                    "name": str(mi.szDevice).replace("\\\\.\\", ""),
                    "left": left,
                    "top": top,
                    "right": right,
                    "bottom": bottom,
                    "work_top": int(mi.rcWork.top),
                    "work_bottom": int(mi.rcWork.bottom),
                    "width": right - left,
                    "height": bottom - top,
                    "dpi": dpi,
                    "scale": round(dpi / 96.0, 3),
                    "is_primary": is_primary,
                }
            )
        return True

    proc_type = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMONITOR, wt.HDC, ctypes.POINTER(RECT), wt.LPARAM)
    ctypes.windll.user32.EnumDisplayMonitors(0, 0, proc_type(_callback), 0)

    # Sort: primary monitor first, then left-to-right
    raw.sort(key=lambda m: (0 if m["is_primary"] else 1, m["left"], m["top"]))

    monitors: list[dict[str, Any]] = []
    for idx, m in enumerate(raw):
        suffix = " (Utama)" if m["is_primary"] else ""
        monitors.append(
            {
                "index": idx,
                **m,
                "label": f"Monitor {idx + 1} — {m['width']}×{m['height']}{suffix}",
            }
        )
    return monitors
