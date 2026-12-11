"""Ways to vanish from the PC itself: a shortcut, Esc three times, or the mouse flung into a corner.

The keyboard is watched by a low-level hook on its own thread that only looks at which
physical key went down; it never sees or keeps what you type. The decision logic (KeyWatch)
has no Windows code in it, so it is tested on any system.
"""

from __future__ import annotations

import ctypes
import sys
import threading
import time

IS_WINDOWS = sys.platform == "win32"
E = 0xE000
ESC = 0x01
MODS = {"ctrl": {0x1D, E | 0x1D}, "alt": {0x38, E | 0x38}, "shift": {0x2A, 0x36}, "win": {E | 0x5B, E | 0x5C}}
ALL_MODS = set().union(*MODS.values())


class KeyWatch:
    """Turns key events into 'fire' calls: the shortcut, or Esc pressed three times quickly."""

    def __init__(self, settings: dict, fire):
        self.s = settings
        self.fire = fire              # fire(reason)
        self.down: set[int] = set()
        self.esc_times: list[float] = []

    def event(self, scan: int, is_down: bool, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        if not is_down:
            self.down.discard(scan)
            return
        if scan in self.down:  # auto-repeat while held
            return
        self.down.add(scan)
        trig = self.s.get("triggers", {})
        hk = trig.get("hotkey") or {}
        if hk.get("on", True) and scan == hk.get("scan") and self._mods_match(hk.get("mods") or []):
            self.fire("hotkey")
            return
        if scan == ESC and trig.get("triple_esc", True) and not (self.down & ALL_MODS):
            self.esc_times = [t for t in self.esc_times if now - t < 0.9] + [now]
            if len(self.esc_times) >= 3:
                self.esc_times = []
                self.fire("esc")
        elif scan != ESC:
            self.esc_times = []

    def _mods_match(self, mods: list[str]) -> bool:
        if not mods:
            return False
        return all(bool(self.down & keys) == (name in mods) for name, keys in MODS.items())


class KeyboardHook:
    """WH_KEYBOARD_LL on a dedicated thread; calls watch.event(scan, down) for every key."""

    def __init__(self, watch: KeyWatch):
        self.watch = watch
        self.thread_id = 0
        self.ok = False
        self._proc = None
        self.last_event = time.perf_counter()

    def start(self) -> bool:
        if not IS_WINDOWS:
            return False
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        class KBD(ctypes.Structure):
            _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                        ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

        class MSG(ctypes.Structure):
            _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT), ("wParam", wintypes.WPARAM),
                        ("lParam", wintypes.LPARAM), ("time", wintypes.DWORD), ("pt", wintypes.POINT)]

        HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = wintypes.HHOOK
        user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t
        user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
        user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        self._user32 = user32
        ready = threading.Event()

        def run():
            def proc(n, wp, lp):
                if n == 0:
                    try:
                        k = ctypes.cast(lp, ctypes.POINTER(KBD)).contents
                        if not k.flags & 0x10:  # ignore keys other programs typed for you
                            scan = k.scanCode | (E if k.flags & 1 else 0)
                            self.last_event = time.perf_counter()
                            self.watch.event(scan, wp in (0x100, 0x104))
                    except Exception:
                        pass
                return user32.CallNextHookEx(None, n, wp, lp)

            self._proc = HOOKPROC(proc)
            self.thread_id = kernel32.GetCurrentThreadId()
            h = user32.SetWindowsHookExW(13, self._proc, kernel32.GetModuleHandleW(None), 0)
            self.ok = bool(h)
            ready.set()
            if not h:
                return
            msg = MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
            user32.UnhookWindowsHookEx(h)

        threading.Thread(target=run, name="Hexora-keys", daemon=True).start()
        ready.wait(3)
        return self.ok

    def stop(self) -> None:
        if IS_WINDOWS and self.thread_id:
            self._user32.PostThreadMessageW(self.thread_id, 0x0012, 0, 0)
            self.thread_id = 0


class CornerWatch:
    """The mouse pushed into a chosen screen corner and held there a moment."""

    def __init__(self, fire, hold: float = 0.25, margin: int = 3):
        self.fire = fire
        self.hold, self.margin = hold, margin
        self.since = None
        self.cool = 0.0
        self.armed = True   # must leave the corner before it can fire again

    def check(self, corner: str, x: int, y: int, screen: tuple[int, int, int, int], now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        if corner in ("", "none"):
            return False
        left, top, right, bottom = screen
        m = self.margin
        hit = {"tl": x <= left + m and y <= top + m, "tr": x >= right - m and y <= top + m,
               "bl": x <= left + m and y >= bottom - m, "br": x >= right - m and y >= bottom - m}.get(corner, False)
        if not hit:
            self.since = None
            self.armed = True
            return False
        if not self.armed:
            return False
        if self.since is None:
            self.since = now
            return False
        if now - self.since >= self.hold and now >= self.cool:
            self.cool = now + 1.0
            self.since = None
            self.armed = False
            self.fire("corner")
            return True
        return False
