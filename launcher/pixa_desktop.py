from __future__ import annotations

import ctypes
import ctypes.wintypes
import logging
import os
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

# Ensure backend package is importable from source (PyInstaller bundles it directly)
if not getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(__file__).resolve().parents[1]
    BACKEND_DIR = PROJECT_ROOT / "backend"
    if BACKEND_DIR.is_dir() and str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

# Enable Per-Monitor DPI Awareness V2 BEFORE importing webview/winforms
from app.services.display_service import ensure_dpi_awareness, list_monitors

ensure_dpi_awareness()

import pystray
import uvicorn
import webview
from PIL import Image, ImageDraw
from pynput import keyboard

from app.config import HOST, PORT
from app.database import get_all_settings, init_db, update_settings
from app.main import app as fastapi_app
from app.services.audio_service import recorder

logger = logging.getLogger("pixa.desktop")
URL = f"http://{HOST}:{PORT}/"

# Logical CSS dimensions (scaled per monitor DPI for exact physical pixel docking)
LOGICAL_EXPANDED_W = 412
LOGICAL_EXPANDED_H = 656
LOGICAL_COLLAPSED_W = 68
LOGICAL_COLLAPSED_H = 144
COLLAPSE_DELAY_SECONDS = 0.36
COLLAPSE_SHRINK_DELAY_SECONDS = 0.28

HWND_TOPMOST = -1
SWP_NOACTIVATE = 0x0010


class _MARGINS(ctypes.Structure):
    _fields_ = [
        ("cxLeftWidth", ctypes.c_int),
        ("cxRightWidth", ctypes.c_int),
        ("cyTopHeight", ctypes.c_int),
        ("cyBottomHeight", ctypes.c_int),
    ]


def create_pixa_icon(size: int = 64) -> Image.Image:
    """Create a sleek obsidian-black Pixa flame mascot icon with white capsule eyes."""
    scale = 4
    hi = size * scale
    img = Image.new("RGBA", (hi, hi), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = int(hi * 0.06)
    draw.rounded_rectangle(
        [pad, pad, hi - pad, hi - pad],
        radius=int(hi * 0.26),
        fill=(244, 245, 248, 255),
        outline=(212, 216, 224, 255),
        width=max(2, int(hi * 0.03)),
    )

    flame_main = (24, 26, 32, 255)
    flame_hi = (78, 84, 96, 255)

    draw.ellipse([int(hi * 0.20), int(hi * 0.36), int(hi * 0.80), int(hi * 0.86)], fill=flame_main)
    draw.polygon(
        [(int(hi * 0.34), int(hi * 0.50)), (int(hi * 0.50), int(hi * 0.14)), (int(hi * 0.66), int(hi * 0.50))],
        fill=flame_main,
    )
    draw.ellipse([int(hi * 0.43), int(hi * 0.14), int(hi * 0.57), int(hi * 0.28)], fill=flame_main)
    draw.ellipse([int(hi * 0.22), int(hi * 0.32), int(hi * 0.42), int(hi * 0.56)], fill=flame_main)
    draw.ellipse([int(hi * 0.58), int(hi * 0.29), int(hi * 0.78), int(hi * 0.54)], fill=flame_main)
    draw.ellipse([int(hi * 0.27), int(hi * 0.39), int(hi * 0.46), int(hi * 0.55)], fill=flame_hi)

    eye_y1, eye_y2 = int(hi * 0.53), int(hi * 0.71)
    draw.rounded_rectangle([int(hi * 0.34), eye_y1, int(hi * 0.45), eye_y2], radius=int(hi * 0.055), fill=(255, 255, 255, 255))
    draw.rounded_rectangle([int(hi * 0.55), eye_y1, int(hi * 0.66), eye_y2], radius=int(hi * 0.055), fill=(255, 255, 255, 255))

    return img.resize((size, size), Image.Resampling.LANCZOS)


def _get_cursor_pos() -> tuple[int, int] | None:
    if sys.platform != "win32":
        return None
    pt = ctypes.wintypes.POINT()
    if ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
        return int(pt.x), int(pt.y)
    return None


def _get_target_monitor(monitor_index: int) -> dict:
    monitors = list_monitors()
    if not monitors:
        return {
            "index": 0,
            "left": 0,
            "top": 0,
            "right": 1920,
            "bottom": 1080,
            "work_top": 0,
            "work_bottom": 1040,
            "width": 1920,
            "height": 1080,
            "scale": 1.0,
        }
    idx = max(0, min(len(monitors) - 1, int(monitor_index)))
    return monitors[idx]


def _apply_native_transparency(window: webview.Window) -> None:
    """Apply DWM sheet-of-glass per-pixel alpha (same technique as Tauri/Nusa) so UI is 100% transparent AND clickable."""
    if sys.platform != "win32":
        return
    try:
        form = getattr(window, "native", None)
        if form is None:
            return
        from System import Action
        from System.Drawing import Color

        def _update() -> None:
            form.BackColor = Color.Black
            form.ShowInTaskbar = False
            form.TopMost = True
            if hasattr(form, "browser") and form.browser is not None:
                try:
                    form.browser.DefaultBackgroundColor = Color.Transparent
                except Exception:
                    pass
            hwnd = int(form.Handle.ToInt64())
            margins = _MARGINS(-1, -1, -1, -1)
            ctypes.windll.dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
            # DWMWCP_DONOTROUND (33 = 1) so Windows 11 never clips the flush right edge
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 33, ctypes.byref(ctypes.c_int(1)), 4
            )
            # DWMWA_BORDER_COLOR = DWMWA_COLOR_NONE (34 = 0xFFFFFFFE) to remove Windows 11 1px border
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 34, ctypes.byref(ctypes.c_uint(0xFFFFFFFE)), 4
            )

        if getattr(form, "InvokeRequired", False):
            form.Invoke(Action(_update))
        else:
            _update()
    except Exception as exc:
        logger.warning("Could not apply DWM glass transparency: %s", exc)


def _set_window_rect(window: webview.Window, x: int, y: int, w: int, h: int) -> None:
    """Position & resize window in exact physical pixels on the target monitor via WinForms UI thread."""
    if sys.platform == "win32":
        try:
            form = getattr(window, "native", None)
            if form is not None:
                from System import Action
                from System.Drawing import Point, Size

                def _apply() -> None:
                    form.MinimumSize = Size(0, 0)
                    form.MaximumSize = Size(0, 0)
                    form.Size = Size(int(w), int(h))
                    form.Location = Point(int(x), int(y))

                if getattr(form, "InvokeRequired", False):
                    form.Invoke(Action(_apply))
                else:
                    _apply()
                return
        except Exception as exc:
            logger.debug("WinForms Size/Location failed, falling back: %s", exc)
    try:
        window.move(int(x), int(y))
        window.resize(int(w), int(h))
    except Exception as exc:
        logger.debug("Fallback move/resize failed: %s", exc)


class NotchController:
    def __init__(
        self,
        window: webview.Window,
        pinned: bool = False,
        monitor_index: int = 0,
        dock_side: str = "right",
        dock_y_percent: int = 50,
    ) -> None:
        self.window = window
        self._lock = threading.Lock()
        self.expanded = False
        self.pinned = pinned
        self.busy = False
        self.monitor_index = max(0, int(monitor_index))
        self.dock_side = "left" if dock_side == "left" else "right"
        self.dock_y_percent = max(5, min(95, int(dock_y_percent)))
        self._outside_since: float | None = None
        self._shrink_timer: threading.Timer | None = None
        with self._lock:
            self._compute_geometry_locked()

    def _get_frame_insets(self) -> tuple[int, int]:
        """Compute invisible DWM frame padding on left & right edges (typically 0-8px on Win11)."""
        if sys.platform != "win32":
            return 0, 0
        try:
            form = getattr(self.window, "native", None)
            if form is None:
                return 0, 0
            hwnd = int(form.Handle.ToInt64())

            class _RECT(ctypes.Structure):
                _fields_ = [
                    ("left", ctypes.c_long),
                    ("top", ctypes.c_long),
                    ("right", ctypes.c_long),
                    ("bottom", ctypes.c_long),
                ]

            win_rect = _RECT()
            ext_rect = _RECT()
            ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(win_rect))
            # DWMWA_EXTENDED_FRAME_BOUNDS = 9
            res = ctypes.windll.dwmapi.DwmGetWindowAttribute(
                hwnd, 9, ctypes.byref(ext_rect), ctypes.sizeof(ext_rect)
            )
            if res == 0:
                left_inset = int(ext_rect.left - win_rect.left)
                right_inset = int(win_rect.right - ext_rect.right)
                left_inset = left_inset if 0 <= left_inset <= 24 else 0
                right_inset = right_inset if 0 <= right_inset <= 24 else 0
                return left_inset, right_inset
        except Exception:
            pass
        return 0, 0

    def _compute_geometry_locked(self) -> None:
        m = _get_target_monitor(self.monitor_index)
        scale = float(m.get("scale", 1.0) or 1.0)
        self.monitor_left = int(m["left"])
        self.monitor_right = int(m["right"])
        work_top = int(m["work_top"])
        work_h = max(200, int(m["work_bottom"]) - work_top)
        left_inset, right_inset = self._get_frame_insets()

        self.exp_w = int(round(LOGICAL_EXPANDED_W * scale))
        self.exp_h = int(round(LOGICAL_EXPANDED_H * scale))
        self.col_w = int(round(LOGICAL_COLLAPSED_W * scale))
        self.col_h = int(round(LOGICAL_COLLAPSED_H * scale))

        if self.dock_side == "left":
            self.exp_x = self.monitor_left - left_inset
            self.col_x = self.monitor_left - left_inset
        else:
            self.exp_x = self.monitor_right - self.exp_w + right_inset
            self.col_x = self.monitor_right - self.col_w + right_inset

        frac = max(0.05, min(0.95, self.dock_y_percent / 100.0))
        work_bottom = int(m["work_bottom"])
        self.exp_y = work_top + int(round(max(0, work_h - self.exp_h) * frac))
        anchor_cy = self.exp_y + self.exp_h // 2
        self.col_y = max(work_top, min(work_bottom - self.col_h, anchor_cy - self.col_h // 2))

    def apply_geometry(self) -> None:
        with self._lock:
            self._compute_geometry_locked()
            if self.expanded:
                rect = (self.exp_x, self.exp_y, self.exp_w, self.exp_h)
            else:
                rect = (self.col_x, self.col_y, self.col_w, self.col_h)
        _set_window_rect(self.window, *rect)

    def set_pinned(self, value: bool) -> None:
        with self._lock:
            self.pinned = bool(value)
            if self.pinned:
                self._outside_since = None

    def get_pinned(self) -> bool:
        with self._lock:
            return self.pinned

    def set_busy(self, value: bool) -> None:
        with self._lock:
            self.busy = bool(value)
            if self.busy:
                self._outside_since = None

    def set_monitor(self, index: int) -> None:
        with self._lock:
            self.monitor_index = max(0, int(index))
            self._outside_since = None
            self._compute_geometry_locked()
            if self.expanded:
                rect = (self.exp_x, self.exp_y, self.exp_w, self.exp_h)
            else:
                rect = (self.col_x, self.col_y, self.col_w, self.col_h)
        _set_window_rect(self.window, *rect)

    def set_dock_position(self, side: str, y_percent: int) -> None:
        with self._lock:
            self.dock_side = "left" if side == "left" else "right"
            self.dock_y_percent = max(5, min(95, int(y_percent)))
            self._outside_since = None
            self._compute_geometry_locked()
            if self.expanded:
                rect = (self.exp_x, self.exp_y, self.exp_w, self.exp_h)
            else:
                rect = (self.col_x, self.col_y, self.col_w, self.col_h)
        _set_window_rect(self.window, *rect)

    def _emit_state(self, expanded: bool) -> None:
        try:
            flag = "true" if expanded else "false"
            self.window.evaluate_js(
                f"window.dispatchEvent(new CustomEvent('pixa:notch-state', {{ detail: {{ expanded: {flag} }} }}));"
            )
        except Exception as exc:
            logger.debug("Emit notch state failed: %s", exc)

    def _cancel_shrink_timer_locked(self) -> None:
        if self._shrink_timer is not None:
            self._shrink_timer.cancel()
            self._shrink_timer = None

    def cancel_timers(self) -> None:
        with self._lock:
            self._cancel_shrink_timer_locked()

    def expand(self) -> None:
        with self._lock:
            self._outside_since = None
            self._cancel_shrink_timer_locked()
            if self.expanded:
                return
            self.expanded = True
            rect = (self.exp_x, self.exp_y, self.exp_w, self.exp_h)
        try:
            self.window.show()
            _set_window_rect(self.window, *rect)
            self._emit_state(True)
        except Exception as exc:
            logger.debug("Notch expand failed: %s", exc)

    def _finish_collapse_resize(self) -> None:
        with self._lock:
            if self.expanded or self.pinned or self.busy:
                return
            rect = (self.col_x, self.col_y, self.col_w, self.col_h)
        _set_window_rect(self.window, *rect)

    def collapse(self) -> None:
        with self._lock:
            if not self.expanded or self.pinned or self.busy:
                return
            self.expanded = False
            self._outside_since = None
            self._cancel_shrink_timer_locked()
            timer = threading.Timer(COLLAPSE_SHRINK_DELAY_SECONDS, self._finish_collapse_resize)
            timer.daemon = True
            self._shrink_timer = timer
        try:
            self._emit_state(False)
            timer.start()
        except Exception as exc:
            logger.debug("Notch collapse failed: %s", exc)

    def poll_loop(self, stop_event: threading.Event) -> None:
        while not stop_event.is_set():
            pos = _get_cursor_pos()
            if pos is not None:
                cx, cy = pos
                action: str | None = None
                with self._lock:
                    if not self.expanded:
                        if self.dock_side == "left":
                            near = (
                                self.monitor_left - 2 <= cx <= self.monitor_left + self.col_w + 14
                                and self.col_y <= cy <= self.col_y + self.col_h
                            )
                        else:
                            near = (
                                self.monitor_right - self.col_w - 14 <= cx <= self.monitor_right + 2
                                and self.col_y <= cy <= self.col_y + self.col_h
                            )
                        if near:
                            action = "expand"
                    elif not self.pinned and not self.busy:
                        if self.dock_side == "left":
                            inside = (
                                self.monitor_left - 2 <= cx <= self.monitor_left + self.exp_w
                                and self.exp_y <= cy <= self.exp_y + self.exp_h
                            )
                        else:
                            inside = (
                                self.exp_x <= cx <= self.monitor_right + 2
                                and self.exp_y <= cy <= self.exp_y + self.exp_h
                            )
                        if inside:
                            self._outside_since = None
                        else:
                            now = time.monotonic()
                            if self._outside_since is None:
                                self._outside_since = now
                            elif (now - self._outside_since) >= COLLAPSE_DELAY_SECONDS:
                                action = "collapse"
                    else:
                        self._outside_since = None

                if action == "expand":
                    self.expand()
                elif action == "collapse":
                    self.collapse()
            time.sleep(0.06)


class PixaBridge:
    def __init__(self, controller_ref: list[NotchController], quit_cb) -> None:  # noqa: ANN001
        self._controller_ref = controller_ref
        self._quit_cb = quit_cb

    def set_always_on_top(self, value: bool) -> bool:
        return self.set_pinned(value)

    def set_pinned(self, value: bool) -> bool:
        if self._controller_ref:
            self._controller_ref[0].set_pinned(bool(value))
        return True

    def set_busy(self, value: bool) -> bool:
        if self._controller_ref:
            self._controller_ref[0].set_busy(bool(value))
        return True

    def set_expanded(self, value: bool) -> bool:
        if self._controller_ref:
            if value:
                self._controller_ref[0].expand()
            else:
                self._controller_ref[0].collapse()
        return True

    def set_monitor(self, index: int) -> bool:
        idx = max(0, int(index))
        if self._controller_ref:
            self._controller_ref[0].set_monitor(idx)
        return True

    def set_dock_position(self, side: str, y_percent: int) -> bool:
        clean_side = "left" if side == "left" else "right"
        clean_y = max(5, min(95, int(y_percent)))
        if self._controller_ref:
            self._controller_ref[0].set_dock_position(clean_side, clean_y)
        return True

    def quit_app(self) -> None:
        self._quit_cb()


_INSTANCE_MUTEX_HANDLE = None


def _acquire_single_instance_mutex() -> bool:
    """Prevent launching duplicate Pixa desktop shells on Windows."""
    global _INSTANCE_MUTEX_HANDLE
    if sys.platform != "win32":
        return True
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, "Local\\PixaDesktopAppMutex")
        if not handle:
            return True
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            kernel32.CloseHandle(handle)
            return False
        _INSTANCE_MUTEX_HANDLE = handle
        return True
    except Exception:
        return True


def _is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.3)
        return sock.connect_ex((host, port)) == 0


def _create_backend_server() -> uvicorn.Server:
    config = uvicorn.Config(
        fastapi_app,
        host=HOST,
        port=PORT,
        log_level="warning",
    )
    return uvicorn.Server(config)


def _wait_for_server(timeout_seconds: float = 12.0) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"http://{HOST}:{PORT}/health", timeout=1) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.2)
    return False


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    if not _acquire_single_instance_mutex():
        logger.warning("Pixa sudah berjalan. Menutup instance duplikat.")
        return

    init_db()
    settings = get_all_settings()
    pinned = settings.get("always_on_top", "false").lower() == "true"
    monitor_index = max(0, int(settings.get("monitor_index", "0") or "0"))
    dock_side = settings.get("dock_side", "right")
    dock_y_percent = max(5, min(95, int(settings.get("dock_y_percent", "50") or "50")))

    server_ref: list[uvicorn.Server] = []
    if not _is_port_open(HOST, PORT):
        server = _create_backend_server()
        server_ref.append(server)
        server_thread = threading.Thread(target=server.run, daemon=True)
        server_thread.start()
        _wait_for_server()
    else:
        logger.warning("Port %s:%s sudah aktif; memakai server lokal yang sedang berjalan.", HOST, PORT)

    m = _get_target_monitor(monitor_index)
    scale = float(m.get("scale", 1.0) or 1.0)
    col_w = int(round(LOGICAL_COLLAPSED_W * scale))
    col_h = int(round(LOGICAL_COLLAPSED_H * scale))
    exp_h = int(round(LOGICAL_EXPANDED_H * scale))
    start_x = int(m["left"]) if dock_side == "left" else int(m["right"]) - col_w
    work_top = int(m["work_top"])
    work_bottom = int(m["work_bottom"])
    work_h = max(200, work_bottom - work_top)
    exp_y = work_top + int(round(max(0, work_h - exp_h) * (dock_y_percent / 100.0)))
    anchor_cy = exp_y + exp_h // 2
    start_y = max(work_top, min(work_bottom - col_h, anchor_cy - col_h // 2))

    controller_ref: list[NotchController] = []
    stop_event = threading.Event()
    quitting = {"value": False}

    def quit_app(icon=None, _item=None) -> None:  # noqa: ANN001
        quitting["value"] = True
        stop_event.set()
        if server_ref:
            server_ref[0].should_exit = True
        try:
            recorder.abort()
        except Exception:
            pass
        if controller_ref:
            try:
                controller_ref[0].cancel_timers()
            except Exception:
                pass
        try:
            hotkey_listener.stop()
        except Exception:
            pass
        if icon is not None:
            try:
                icon.stop()
            except Exception:
                pass
        try:
            if controller_ref:
                controller_ref[0].window.destroy()
        except Exception:
            pass
        os._exit(0)

    bridge = PixaBridge(controller_ref, quit_app)

    window = webview.create_window(
        title="Pixa",
        url=URL,
        width=col_w,
        height=col_h,
        x=start_x,
        y=start_y,
        frameless=True,
        transparent=True,
        shadow=False,
        on_top=True,
        resizable=False,
        easy_drag=False,
        text_select=True,
        background_color="#000000",
        js_api=bridge,
    )

    controller = NotchController(
        window,
        pinned=pinned,
        monitor_index=monitor_index,
        dock_side=dock_side,
        dock_y_percent=dock_y_percent,
    )
    controller_ref.append(controller)

    def on_loaded() -> None:
        _apply_native_transparency(window)
        controller.apply_geometry()

    window.events.loaded += on_loaded

    def on_closing() -> bool:
        if quitting["value"]:
            return True
        controller.collapse()
        return False

    window.events.closing += on_closing

    def show_window(_icon=None, _item=None) -> None:  # noqa: ANN001
        controller.expand()

    def toggle_record(_icon=None, _item=None) -> None:  # noqa: ANN001
        try:
            controller.expand()
            window.evaluate_js("window.dispatchEvent(new CustomEvent('pixa:toggle-record'));")
        except Exception as exc:
            logger.debug("Hotkey dispatch error: %s", exc)

    def toggle_pin(_icon=None, _item=None) -> None:  # noqa: ANN001
        new_val = not controller.get_pinned()
        controller.set_pinned(new_val)
        update_settings({"always_on_top": "true" if new_val else "false"})
        try:
            window.evaluate_js("window.dispatchEvent(new CustomEvent('pixa:settings-changed'));")
        except Exception as exc:
            logger.debug("Settings changed event error: %s", exc)

    tray_icon = pystray.Icon(
        "pixa",
        create_pixa_icon(64),
        "Pixa — Voice to Prompt",
        menu=pystray.Menu(
            pystray.MenuItem("Buka Pixa", show_window, default=True),
            pystray.MenuItem("Rekam / Stop (Ctrl+Shift+Space)", toggle_record),
            pystray.MenuItem("Toggle Pin (Tetap Terbuka)", toggle_pin),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", quit_app),
        ),
    )

    hotkey_listener = keyboard.GlobalHotKeys({"<ctrl>+<shift>+<space>": toggle_record})
    hotkey_listener.daemon = True
    hotkey_listener.start()

    poll_thread = threading.Thread(target=controller.poll_loop, args=(stop_event,), daemon=True)
    poll_thread.start()

    tray_thread = threading.Thread(target=tray_icon.run, daemon=True)
    tray_thread.start()

    webview.start(gui="edgechromium", debug=False)


if __name__ == "__main__":
    main()
