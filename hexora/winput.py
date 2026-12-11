"""Mouse, keyboard, media keys and power commands through Win32 SendInput (ctypes, no pywin32).

Every function is a no-op outside Windows so the server can be developed and tested anywhere.
Safe to call from any thread.
"""

from __future__ import annotations

import subprocess
import sys
import threading

IS_WINDOWS = sys.platform == "win32"

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_UNICODE = 0x1, 0x2, 0x4
MOUSEEVENTF_MOVE = 0x1
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x2, 0x4
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP = 0x8, 0x10
MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP = 0x20, 0x40
MOUSEEVENTF_WHEEL, MOUSEEVENTF_HWHEEL = 0x800, 0x1000

BUTTONS = {"left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
           "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
           "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP)}

VK = {
    "backspace": 0x08, "tab": 0x09, "enter": 0x0D, "shift": 0x10, "ctrl": 0x11, "alt": 0x12, "pause": 0x13,
    "capslock": 0x14, "esc": 0x1B, "space": 0x20, "pageup": 0x21, "pagedown": 0x22, "end": 0x23, "home": 0x24,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "printscreen": 0x2C, "insert": 0x2D, "delete": 0x2E,
    "win": 0x5B, "apps": 0x5D,
    "volmute": 0xAD, "voldown": 0xAE, "volup": 0xAF, "next": 0xB0, "prev": 0xB1, "stop": 0xB2, "play": 0xB3,
}
VK.update({"+": 0xBB, "=": 0xBB, "-": 0xBD, ".": 0xBE, ",": 0xBC})
VK.update({f"f{i}": 0x6F + i for i in range(1, 13)})
VK.update({chr(c).lower(): c for c in range(ord("A"), ord("Z") + 1)})
VK.update({str(d): 0x30 + d for d in range(10)})
EXTENDED = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B, 0x5D,
            0xAD, 0xAE, 0xAF, 0xB0, 0xB1, 0xB2, 0xB3}
MEDIA = {"play": "play", "next": "next", "prev": "prev", "stop": "stop",
         "volup": "volup", "voldown": "voldown", "mute": "volmute"}

if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    ULONG_PTR = ctypes.c_size_t

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]

    class _U(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _anonymous_ = ("u",)
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT

_lock = threading.Lock()
_held: set[str] = set()


def _send(items: list) -> None:
    if not IS_WINDOWS or not items:
        return
    arr = (INPUT * len(items))(*items)
    with _lock:
        user32.SendInput(len(items), arr, ctypes.sizeof(INPUT))


def _mouse(flags: int, dx: int = 0, dy: int = 0, data: int = 0):
    i = INPUT(type=INPUT_MOUSE)
    i.mi = MOUSEINPUT(dx, dy, data & 0xFFFFFFFF, flags, 0, 0)
    return i


def _key(vk: int, up: bool = False, scan: int = 0, unicode: bool = False):
    flags = (KEYEVENTF_KEYUP if up else 0)
    if unicode:
        flags |= KEYEVENTF_UNICODE
    elif vk in EXTENDED:
        flags |= KEYEVENTF_EXTENDEDKEY
    i = INPUT(type=INPUT_KEYBOARD)
    i.ki = KEYBDINPUT(0 if unicode else vk, scan, flags, 0, 0)
    return i


# ------------------------------------------------------------------ mouse
def move(dx: float, dy: float) -> None:
    dx, dy = int(round(dx)), int(round(dy))
    if dx or dy:
        _send([_mouse(MOUSEEVENTF_MOVE, dx, dy)])


def click(button: str = "left", double: bool = False) -> None:
    down, up = BUTTONS.get(button, BUTTONS["left"])
    seq = [_mouse(down), _mouse(up)] if IS_WINDOWS else []
    _send(seq * (2 if double else 1))


def button(button: str, pressed: bool) -> None:
    down, up = BUTTONS.get(button, BUTTONS["left"])
    if IS_WINDOWS:
        _send([_mouse(down if pressed else up)])
    (_held.add if pressed else _held.discard)("mouse:" + button)


def scroll(dy: float, dx: float = 0) -> None:
    items = []
    if IS_WINDOWS:
        if dy:
            items.append(_mouse(MOUSEEVENTF_WHEEL, data=int(dy)))
        if dx:
            items.append(_mouse(MOUSEEVENTF_HWHEEL, data=int(dx)))
    _send(items)


# ------------------------------------------------------------------ keyboard
def key(name: str) -> bool:
    vk = VK.get(name)
    if vk is None:
        return False
    if IS_WINDOWS:
        _send([_key(vk), _key(vk, up=True)])
    return True


def combo(names: list[str]) -> bool:
    vks = [VK.get(n) for n in names]
    if not vks or any(v is None for v in vks):
        return False
    if IS_WINDOWS:
        _send([_key(v) for v in vks] + [_key(v, up=True) for v in reversed(vks)])
    return True


def type_text(text: str) -> None:
    """Type any Unicode text into whatever has focus (Turkish letters, emoji too)."""
    if not IS_WINDOWS:
        return
    items = []
    for ch in text.replace("\r\n", "\n"):
        if ch == "\n":
            items += [_key(VK["enter"]), _key(VK["enter"], up=True)]
            continue
        if ch == "\t":
            items += [_key(VK["tab"]), _key(VK["tab"], up=True)]
            continue
        data = ch.encode("utf-16-le")
        for k in range(0, len(data), 2):  # surrogate pairs go as two units
            unit = int.from_bytes(data[k:k + 2], "little")
            items += [_key(0, scan=unit, unicode=True), _key(0, up=True, scan=unit, unicode=True)]
    for start in range(0, len(items), 200):
        _send(items[start:start + 200])


def release_all() -> None:
    """Let go of any mouse button a phone left pressed (e.g. it disconnected mid-drag)."""
    for h in list(_held):
        if h.startswith("mouse:"):
            button(h.split(":", 1)[1], False)
    _held.clear()


def media(name: str) -> bool:
    k = MEDIA.get(name)
    return key(k) if k else False


# ------------------------------------------------------------------ power
def lock() -> None:
    if IS_WINDOWS:
        user32.LockWorkStation()


def monitor_off() -> None:
    if IS_WINDOWS:
        user32.PostMessageW(0xFFFF, 0x0112, 0xF170, 2)  # HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER


def sleep() -> None:
    if IS_WINDOWS:
        ctypes.windll.powrprof.SetSuspendState(0, 1, 0)


def shutdown(restart: bool = False) -> None:
    if IS_WINDOWS:
        subprocess.Popen(["shutdown", "/r" if restart else "/s", "/t", "0"], creationflags=0x08000000)


def open_url(url: str) -> bool:
    if not url.lower().startswith(("http://", "https://")):
        return False
    import webbrowser
    webbrowser.open(url)
    return True
