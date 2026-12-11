"""What's playing, the volume mixer and screen brightness.

Each part is optional: if its library is missing or Windows says no, it reports itself
unavailable and the phone simply hides that control.
  - now playing: Windows media session (pywinrt packages winrt-Windows.Media.Control …)
  - volume:      Core Audio through pycaw
  - brightness:  WMI (laptop panels) and DDC/CI (most external monitors)
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import os
import queue
import subprocess
import sys
import threading
import time

IS_WINDOWS = sys.platform == "win32"


# ====================================================================== now playing
class NowPlaying:
    """Polls the current Windows media session once a second and reports changes."""

    def __init__(self, on_change):
        self.on_change = on_change
        self.state: dict = {"available": False}
        self._cmds: "queue.Queue[tuple]" = queue.Queue()
        self._thumb_key = None
        self._thumb = None
        self.available = False
        if IS_WINDOWS:
            threading.Thread(target=self._thread, daemon=True, name="hexora-media").start()

    def command(self, what: str, arg=None) -> bool:
        if not self.available:
            return False
        self._cmds.put((what, arg))
        return True

    def _thread(self):
        try:
            from winrt.windows.media.control import \
                GlobalSystemMediaTransportControlsSessionManager as Manager  # type: ignore
        except Exception:
            return
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            manager = loop.run_until_complete(Manager.request_async())
        except Exception:
            return
        self.available = True
        last = None
        while True:
            try:
                session = manager.get_current_session()
                while not self._cmds.empty():
                    what, arg = self._cmds.get_nowait()
                    if session is None:
                        continue
                    if what == "play":
                        loop.run_until_complete(session.try_toggle_play_pause_async())
                    elif what == "next":
                        loop.run_until_complete(session.try_skip_next_async())
                    elif what == "prev":
                        loop.run_until_complete(session.try_skip_previous_async())
                    elif what == "seek" and arg is not None:
                        loop.run_until_complete(session.try_change_playback_position_async(int(float(arg) * 10_000_000)))
                state = loop.run_until_complete(self._read(session)) if session else {"available": True, "active": False}
                sig = (state.get("title"), state.get("artist"), state.get("playing"), state.get("thumb_id"),
                       int(state.get("position", 0)) // 5)
                if sig != last:
                    last = sig
                    self.state = state
                    self.on_change(state)
                else:
                    self.state = state
            except Exception:
                pass
            time.sleep(1.0)

    async def _read(self, session) -> dict:
        props = await session.try_get_media_properties_async()
        info = session.get_playback_info()
        tl = session.get_timeline_properties()
        status = int(getattr(info, "playback_status", 0))
        app = str(getattr(session, "source_app_user_model_id", "") or "")
        app = app.split("!")[0].split("_")[0].replace(".exe", "")
        app = {"Spotify": "Spotify", "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox",
               "Microsoft.ZuneMusic": "Medya Oynatıcı", "vlc": "VLC"}.get(app, app.split(".")[-1] if app else "")

        def secs(td) -> float:
            try:
                return td.total_seconds()
            except AttributeError:
                return float(getattr(td, "duration", 0)) / 10_000_000
        state = {"available": True, "active": True, "title": props.title or "", "artist": props.artist or "",
                 "album": props.album_title or "", "playing": status == 4, "app": app,
                 "position": max(0.0, secs(tl.position)), "duration": max(0.0, secs(tl.end_time)),
                 "at": time.time()}
        key = (state["title"], state["artist"], state["album"])
        if key != self._thumb_key:
            self._thumb_key = key
            self._thumb = None
            try:
                if props.thumbnail:
                    self._thumb = await self._read_thumb(props.thumbnail)
            except Exception:
                self._thumb = None
        if self._thumb:
            state["thumb_id"] = hashlib.sha1(self._thumb).hexdigest()[:10]
        return state

    @staticmethod
    async def _read_thumb(ref) -> bytes | None:
        from winrt.windows.storage.streams import Buffer, InputStreamOptions  # type: ignore
        stream = await ref.open_read_async()
        size = int(stream.size)
        if not size or size > 4_000_000:
            return None
        buf = Buffer(size)
        res = await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
        try:
            return bytes(memoryview(res))
        except TypeError:
            from winrt.windows.storage.streams import DataReader  # type: ignore
            reader = DataReader.from_buffer(res)
            out = bytearray(res.length)
            reader.read_bytes(out)
            return bytes(out)

    def thumb(self) -> bytes | None:
        return self._thumb


# ====================================================================== volume
def _nice(exe: str) -> str:
    base = os.path.splitext(exe)[0]
    names = {"spotify": "Spotify", "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "discord": "Discord",
             "vlc": "VLC", "teams": "Teams", "ms-teams": "Teams", "zoom": "Zoom", "steam": "Steam",
             "obs64": "OBS", "whatsapp": "WhatsApp", "telegram": "Telegram"}
    return names.get(base.lower(), base[:1].upper() + base[1:])


class Volume:
    """Master volume and per-app volume, run on one COM thread."""

    def __init__(self):
        self.available = False
        self._q: "queue.Queue[tuple]" = queue.Queue()
        self._state: dict = {"available": False}
        self._ready = threading.Event()
        if IS_WINDOWS:
            threading.Thread(target=self._thread, daemon=True, name="hexora-audio").start()
            self._ready.wait(4)

    def _thread(self):
        try:
            import comtypes  # type: ignore
            comtypes.CoInitialize()
            from ctypes import POINTER, cast
            from comtypes import CLSCTX_ALL  # type: ignore
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume  # type: ignore
        except Exception:
            self._ready.set()
            return

        def endpoint():
            dev = AudioUtilities.GetSpeakers()
            ev = getattr(dev, "EndpointVolume", None)
            if ev is not None:
                return ev
            iface = dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            return cast(iface, POINTER(IAudioEndpointVolume))
        try:
            ev = endpoint()
            ev.GetMasterVolumeLevelScalar()
            self.available = True
        except Exception:
            self._ready.set()
            return
        self._ready.set()
        while True:
            job, arg, reply = self._q.get()
            try:
                if job == "read":
                    try:
                        ev = endpoint()  # default device may have changed (headphones)
                    except Exception:
                        pass
                    sessions = []
                    for s in AudioUtilities.GetAllSessions():
                        try:
                            if not s.Process:
                                continue
                            v = s.SimpleAudioVolume
                            sessions.append({"id": f"{s.Process.name()}:{s.ProcessId}", "name": _nice(s.Process.name()),
                                             "vol": round(v.GetMasterVolume(), 3), "muted": bool(v.GetMute())})
                        except Exception:
                            continue
                    merged: dict[str, dict] = {}
                    for s in sessions:  # one row per app (Chrome has many processes)
                        if s["name"] not in merged:
                            merged[s["name"]] = s
                    reply.put({"available": True, "master": round(ev.GetMasterVolumeLevelScalar(), 3),
                               "muted": bool(ev.GetMute()), "sessions": list(merged.values())})
                elif job == "master":
                    ev.SetMasterVolumeLevelScalar(max(0.0, min(1.0, float(arg))), None)
                    reply.put(True)
                elif job == "mute":
                    ev.SetMute(1 if arg else 0, None)
                    reply.put(True)
                elif job in ("session", "session_mute"):
                    sid, val = arg
                    name = sid.split(":")[0]
                    for s in AudioUtilities.GetAllSessions():
                        if s.Process and s.Process.name() == name:
                            if job == "session":
                                s.SimpleAudioVolume.SetMasterVolume(max(0.0, min(1.0, float(val))), None)
                            else:
                                s.SimpleAudioVolume.SetMute(1 if val else 0, None)
                    reply.put(True)
            except Exception:
                reply.put(None)

    def _call(self, job, arg=None, timeout=3):
        if not self.available:
            return None
        reply: "queue.Queue" = queue.Queue()
        self._q.put((job, arg, reply))
        try:
            return reply.get(timeout=timeout)
        except queue.Empty:
            return None

    def read(self) -> dict:
        return self._call("read") or {"available": False}

    def set_master(self, v: float):
        return self._call("master", v)

    def set_mute(self, on: bool):
        return self._call("mute", on)

    def set_session(self, sid: str, v: float):
        return self._call("session", (sid, v))

    def set_session_mute(self, sid: str, on: bool):
        return self._call("session_mute", (sid, on))


# ====================================================================== brightness
class Brightness:
    def __init__(self):
        self.value: int | None = None
        self.available = False
        self._pending: int | None = None
        self._lock = threading.Lock()
        if IS_WINDOWS:
            threading.Thread(target=self._probe, daemon=True).start()

    def _ps(self, script: str) -> str:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                           capture_output=True, timeout=10, creationflags=0x08000000)
        return r.stdout.decode("utf-8", "replace").strip()

    def _probe(self):
        try:
            out = self._ps("(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness -ErrorAction Stop | "
                           "Select-Object -First 1).CurrentBrightness")
            if out.isdigit():
                self.value, self.available = int(out), True
                return
        except Exception:
            pass
        v = self._ddc(None)
        if v is not None:
            self.value, self.available = v, True

    def _ddc(self, set_to: int | None) -> int | None:
        """External monitors over DDC/CI. Returns the brightness of the first monitor that answers."""
        try:
            import ctypes
            from ctypes import wintypes
            dxva2 = ctypes.windll.dxva2
            user32 = ctypes.windll.user32

            class PHYSICAL_MONITOR(ctypes.Structure):
                _fields_ = [("hPhysicalMonitor", wintypes.HANDLE), ("szPhysicalMonitorDescription", wintypes.WCHAR * 128)]
            handles = []
            Proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                                      wintypes.LPARAM)

            def cb(hmon, hdc, rect, data):
                handles.append(hmon)
                return True
            user32.EnumDisplayMonitors(None, None, Proc(cb), 0)
            result = None
            for hmon in handles:
                n = wintypes.DWORD()
                if not dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(hmon, ctypes.byref(n)) or not n.value:
                    continue
                arr = (PHYSICAL_MONITOR * n.value)()
                if not dxva2.GetPhysicalMonitorsFromHMONITOR(hmon, n.value, arr):
                    continue
                for pm in arr:
                    lo, cur, hi = wintypes.DWORD(), wintypes.DWORD(), wintypes.DWORD()
                    if dxva2.GetMonitorBrightness(pm.hPhysicalMonitor, ctypes.byref(lo), ctypes.byref(cur), ctypes.byref(hi)):
                        span = max(1, hi.value - lo.value)
                        if set_to is not None:
                            dxva2.SetMonitorBrightness(pm.hPhysicalMonitor, lo.value + span * set_to // 100)
                            result = set_to
                        elif result is None:
                            result = int(round((cur.value - lo.value) * 100 / span))
                dxva2.DestroyPhysicalMonitors(n.value, arr)
            return result
        except Exception:
            return None

    def set(self, v: int) -> None:
        """Debounced: the slider sends many values, only the last one is applied."""
        v = max(0, min(100, int(v)))
        self.value = v
        with self._lock:
            busy = self._pending is not None
            self._pending = v
        if not busy:
            threading.Thread(target=self._apply, daemon=True).start()

    def _apply(self):
        while True:
            time.sleep(0.15)
            with self._lock:
                v = self._pending
            try:
                self._ps("Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods -ErrorAction "
                         f"SilentlyContinue | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{Timeout=0;Brightness={v}}}")
            except Exception:
                pass
            self._ddc(v)
            with self._lock:
                if self._pending == v:
                    self._pending = None
                    return


def b64(data: bytes | None) -> str | None:
    return base64.b64encode(data).decode() if data else None
