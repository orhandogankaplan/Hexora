"""What Hexora can do on the PC. Every method is safe to call anywhere (it does nothing off Windows)."""

from __future__ import annotations

import datetime as dt
import os
import re
import subprocess
import sys
import time
import urllib.parse

from . import turkish as tr
from .brain import first_sentences, http_json

IS_WINDOWS = sys.platform == "win32"

# app name (as resolved by the brain) -> process name, for closing
PROCESS = {"google chrome": "chrome.exe", "chrome": "chrome.exe", "spotify": "spotify.exe", "discord": "discord.exe",
           "whatsapp": "whatsapp.exe", "telegram": "telegram.exe", "steam": "steam.exe", "edge": "msedge.exe",
           "microsoft edge": "msedge.exe", "firefox": "firefox.exe", "opera": "opera.exe", "brave": "brave.exe",
           "visual studio code": "code.exe", "word": "winword.exe", "excel": "excel.exe", "powerpoint": "powerpnt.exe",
           "outlook": "outlook.exe", "zoom": "zoom.exe", "teams": "ms-teams.exe", "notepad": "notepad.exe",
           "calculator": "calculatorapp.exe", "paint": "mspaint.exe", "obs studio": "obs64.exe", "obs": "obs64.exe",
           "vlc": "vlc.exe", "github desktop": "githubdesktop.exe", "epic games launcher": "epicgameslauncher.exe",
           "task manager": "taskmgr.exe"}


class BaseDevice:
    def __init__(self, on_save=lambda: None):
        from . import apps, media, winput
        self.winput = winput
        self.apps = apps.AppList()
        self.apps.load_async()
        self.volume = media.Volume()
        self.bright = media.Brightness()
        self.playing = media.NowPlaying(lambda s: None)
        self.on_save = on_save
        self._rates: dict = {}
        self._geo: dict = {}

    def saved(self):
        self.on_save()

    # ---------------------------------------------------------------- apps
    def _folded(self) -> dict[str, dict]:
        self.apps.ready.wait(5)
        return {tr.fold(a["name"]): a for a in self.apps.items}

    def app_names(self) -> list[str]:
        return list(self._folded())

    def app_title(self, app: str) -> str:
        a = self._folded().get(app)
        if a:
            return a["name"]
        return {"calculator": "Hesap Makinesi", "notepad": "Not Defteri", "explorer": "Dosya Gezgini",
                "task manager": "Görev Yöneticisi", "settings": "Ayarlar", "control panel": "Denetim Masası",
                "paint": "Paint", "camera": "Kamera", "terminal": "Terminal", "cmd": "Komut İstemi",
                "snipping tool": "Ekran Alıntısı", "google chrome": "Chrome"}.get(app, app.title())

    def open_app(self, app: str) -> bool:
        from .brain import BUILTIN_APPS
        if app in BUILTIN_APPS:
            return self._start(BUILTIN_APPS[app])
        a = self._folded().get(app)
        if a:
            return self.apps.launch(a["id"])
        return self._start(app)

    def _start(self, target: str) -> bool:
        if not IS_WINDOWS:
            return False
        try:
            os.startfile(target)  # noqa: S606 - an app the user asked for by name
            return True
        except OSError:
            return False

    def close_app(self, app: str) -> int:
        """Ask every window of that program to close (like clicking X). Returns how many processes."""
        if not IS_WINDOWS:
            return 0
        exe = PROCESS.get(app)
        names = {exe} if exe else set()
        try:
            import psutil
            key = re.sub(r"[^a-z0-9]", "", app.split()[0] if app else "")
            for p in psutil.process_iter(["name"]):
                n = (p.info["name"] or "").lower()
                if not exe and key and len(key) >= 3 and n.startswith(key):
                    names.add(n)
            if not names:
                return 0
            count = sum(1 for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() in names)
        except Exception:
            count = 1 if names else 0
        for n in names:
            subprocess.run(["taskkill", "/IM", n], capture_output=True, creationflags=0x08000000)
        return count

    def close_window(self) -> bool:
        if not IS_WINDOWS:
            return False
        return self.winput.combo(["alt", "f4"])

    def open_url(self, url: str) -> bool:
        return self.winput.open_url(url) if IS_WINDOWS else False

    # ---------------------------------------------------------------- sound & screen
    def get_volume(self) -> int:
        st = self.volume.read()
        return int(round(st.get("master", 0.5) * 100))

    def set_volume(self, v: int):
        self.volume.set_mute(False)
        self.volume.set_master(v / 100)

    def change_volume(self, d: int) -> int:
        v = max(0, min(100, self.get_volume() + d))
        self.set_volume(v)
        return v

    def mute(self, on: bool):
        if self.volume.set_mute(on) is None:
            self.winput.media("mute")

    def get_brightness(self) -> int:
        return int(self.bright.value if self.bright.value is not None else 50)

    def set_brightness(self, v: int) -> bool:
        if not self.bright.available:
            return False
        self.bright.set(v)
        return True

    def now_playing(self) -> str:
        s = self.playing.state
        if not s.get("active") or not s.get("title"):
            return ""
        who = s.get("artist")
        return f"{who} - {s['title']}" if who else s["title"]

    def media(self, cmd: str):
        st = self.playing.state
        if cmd in ("play", "pause"):
            # play/pause is one key: only press it when it would do what was asked
            if st.get("active") and bool(st.get("playing")) == (cmd == "play"):
                return
            if not self.playing.command("play"):
                self.winput.media("play")
        elif not self.playing.command(cmd):
            self.winput.media(cmd)

    def screenshot(self) -> str | None:
        try:
            from PySide6.QtGui import QGuiApplication
            scr = QGuiApplication.primaryScreen()
            pm = scr.grabWindow(0)
            folder = os.path.join(os.path.expanduser("~"), "Pictures", "Hexora")
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, dt.datetime.now().strftime("Ekran %Y-%m-%d %H.%M.%S.png"))
            return path if pm.save(path) else None
        except Exception:
            return None

    def show_desktop(self):
        if IS_WINDOWS:
            self.winput.combo(["win", "d"])

    def lock(self):
        self.winput.lock()

    def sleep(self):
        self.winput.sleep()

    def shutdown_in(self, seconds: int, restart: bool = False):
        if IS_WINDOWS:
            subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=0x08000000)
            subprocess.Popen(["shutdown", "/r" if restart else "/s", "/t", str(max(0, int(seconds)))],
                             creationflags=0x08000000)

    def cancel_shutdown(self):
        if IS_WINDOWS:
            subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=0x08000000)

    def clipboard_text(self) -> str:
        try:
            from PySide6.QtGui import QGuiApplication
            return QGuiApplication.clipboard().text()
        except Exception:
            return ""

    def type_text(self, text: str):
        time.sleep(0.25)  # let the key that triggered Hexora come back up first
        self.winput.type_text(text)

    # ---------------------------------------------------------------- the internet (free, no keys)
    def rate(self, src: str, dst: str) -> float | None:
        key = (src, dst)
        hit = self._rates.get(key)
        if hit and time.time() - hit[0] < 600:
            return hit[1]
        try:
            j = http_json(f"https://api.frankfurter.app/latest?from={src}&to={dst}")
            v = float(j["rates"][dst])
        except Exception:
            try:  # second source, also free
                j = http_json(f"https://open.er-api.com/v6/latest/{src}")
                v = float(j["rates"][dst])
            except Exception:
                return None
        self._rates[key] = (time.time(), v)
        return v

    def weather(self, city: str) -> dict | None:
        try:
            geo = self._geo.get(city)
            if not geo:
                q = urllib.parse.quote(city)
                g = http_json(f"https://geocoding-api.open-meteo.com/v1/search?name={q}&count=1&language=tr")
                r = (g.get("results") or [None])[0]
                if not r:
                    return None
                geo = (r["latitude"], r["longitude"], r.get("name") or city)
                self._geo[city] = geo
            lat, lon, name = geo
            w = http_json("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&current=temperature_2m,"
                          "weather_code&daily=temperature_2m_max,temperature_2m_min,weather_code,"
                          "precipitation_probability_max&timezone=auto&forecast_days=2" % (lat, lon))
            d = w["daily"]

            def day(i):
                rain = d.get("precipitation_probability_max", [None, None])[i]
                return {"max": d["temperature_2m_max"][i], "min": d["temperature_2m_min"][i],
                        "code": d["weather_code"][i], "rain": rain}
            return {"name": name, "now": {"temp": w["current"]["temperature_2m"], "code": w["current"]["weather_code"]},
                    "today": day(0), "tomorrow": day(1)}
        except Exception:
            return None

    def wiki(self, topic: str) -> str | None:
        try:
            q = urllib.parse.quote(topic)
            s = http_json(f"https://tr.wikipedia.org/w/api.php?action=opensearch&search={q}&limit=1&namespace=0&format=json")
            if not s or not s[1]:
                return None
            title = urllib.parse.quote(s[1][0].replace(" ", "_"))
            j = http_json(f"https://tr.wikipedia.org/api/rest_v1/page/summary/{title}")
            text = j.get("extract") or ""
            return first_sentences(text) if text else None
        except Exception:
            return None


# ====================================================================== second set of abilities
import html as _html  # noqa: E402
import json  # noqa: E402
import json as _json  # noqa: E402
import urllib.request as _ur  # noqa: E402
import xml.etree.ElementTree as _ET  # noqa: E402

NEWS_FEEDS = ["https://www.trthaber.com/manset_articles.rss", "https://www.ntv.com.tr/gundem.rss",
              "https://www.haberturk.com/rss/manset.xml"]
SCORE_LEAGUES = ["tur.1", "uefa.champions", "uefa.europa", "eng.1", "esp.1", "ger.1", "ita.1", "fra.1", "tur.cup"]
SETTINGS_PAGES = {"nightlight": "ms-settings:nightlight", "focus": "ms-settings:quiethours",
                  "wifi": "ms-settings:network-wifi", "bluetooth": "ms-settings:bluetooth"}


def _get(url: str, timeout: float = 8, headers: dict | None = None) -> bytes:
    req = _ur.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Hexora/1.0", **(headers or {})})
    with _ur.urlopen(req, timeout=timeout) as r:
        return r.read()


def _known(name: str) -> str:
    if not IS_WINDOWS:
        return os.path.expanduser("~")
    try:
        from . import winapi
        return winapi.known_folder(name)
    except Exception:
        return os.path.join(os.path.expanduser("~"), {"downloads": "Downloads", "desktop": "Desktop",
                                                     "documents": "Documents", "pictures": "Pictures",
                                                     "videos": "Videos", "music": "Music"}.get(name, ""))


class MoreDevice:
    # ---------------------------------------------------------------- music
    def play_song(self, query: str) -> bool:
        """The first YouTube result for the song, playing at once (no account or key needed)."""
        try:
            page = _get("https://www.youtube.com/results?search_query=" + urllib.parse.quote(query) + "&hl=tr",
                        headers={"Accept-Language": "tr"}).decode("utf-8", "ignore")
            m = re.search(r'"videoId":"([\w-]{11})"', page)
            if m:
                return self.open_url(f"https://www.youtube.com/watch?v={m.group(1)}&autoplay=1")
        except Exception:
            pass
        return self.open_url("https://www.youtube.com/results?search_query=" + urllib.parse.quote(query))

    # ---------------------------------------------------------------- windows
    def _windows_of(self, app: str | None) -> list[int]:
        if not IS_WINDOWS:
            return []
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        if app is None:
            h = user32.GetForegroundWindow()
            return [h] if h else []
        exe = PROCESS.get(app, "")
        key = re.sub(r"[^a-z0-9]", "", (app or "").split()[0]) if app else ""
        try:
            import psutil
        except ImportError:
            return []
        out = []
        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(hwnd, _l):
            if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0 and not user32.GetWindow(hwnd, 4):
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                try:
                    n = psutil.Process(pid.value).name().lower()
                except Exception:
                    return True
                if n == exe or (key and len(key) >= 3 and n.startswith(key)):
                    out.append(int(hwnd))
            return True
        user32.EnumWindows(WNDENUMPROC(cb), 0)
        return out

    def focus(self, app: str) -> bool:
        wins = self._windows_of(app)
        if not wins:
            return False
        import ctypes
        user32 = ctypes.windll.user32
        h = wins[0]
        if user32.IsIconic(h):
            user32.ShowWindow(h, 9)
        # Windows only lets the program in front hand over focus; a tap of Alt makes that allowed
        user32.keybd_event(0x12, 0, 0, 0)
        user32.keybd_event(0x12, 0, 2, 0)
        return bool(user32.SetForegroundWindow(h))

    def snap(self, app: str | None, how: str) -> bool:
        if app is not None and not self.focus(app):
            return False
        time.sleep(0.15)
        keys = {"left": ["win", "left"], "right": ["win", "right"], "max": ["win", "up"], "min": ["win", "down"]}[how]
        return self.winput.combo(keys) if IS_WINDOWS else False

    # ---------------------------------------------------------------- files
    def open_folder(self, key: str) -> bool:
        path = _known(key)
        return self._start(path) if os.path.isdir(path) else False

    def open_path(self, path: str) -> bool:
        return self._start(path)

    def find_file(self, name: str = "", exts=(), folder: str | None = None, between=None) -> dict | None:
        roots = [_known(folder)] if folder else [_known(k) for k in ("desktop", "downloads", "documents", "pictures",
                                                                     "videos")]
        want = tr.fold(name).split() if name else []
        best = None
        seen = 0
        for root in roots:
            if not root or not os.path.isdir(root):
                continue
            for dirpath, dirs, files in os.walk(root):
                depth = dirpath[len(root):].count(os.sep)
                dirs[:] = [d for d in dirs if not d.startswith((".", "$")) and d not in ("node_modules", "AppData")]
                if depth >= 3:
                    dirs[:] = []
                for fn in files:
                    seen += 1
                    if seen > 40000:
                        break
                    low = fn.lower()
                    if exts and not low.endswith(tuple(exts)):
                        continue
                    if want and not all(w in tr.fold(fn) for w in want):
                        continue
                    p = os.path.join(dirpath, fn)
                    try:
                        mt = os.path.getmtime(p)
                    except OSError:
                        continue
                    if between and not (between[0].timestamp() <= mt < between[1].timestamp()):
                        continue
                    if best is None or mt > best["mtime"]:
                        best = {"path": p, "name": fn, "folder": os.path.basename(dirpath) or dirpath, "mtime": mt}
        return best

    # ---------------------------------------------------------------- calendar
    def add_to_google_calendar(self, title: str, when: dt.datetime) -> bool:
        """Opens Google Calendar with the event filled in; one click on Save and it's there."""
        start = when.astimezone(dt.timezone.utc)
        end = start + dt.timedelta(hours=1)
        f = "%Y%m%dT%H%M%SZ"
        url = ("https://calendar.google.com/calendar/render?action=TEMPLATE&text=" + urllib.parse.quote(title) +
               f"&dates={start.strftime(f)}/{end.strftime(f)}")
        return self.open_url(url)

    def ics_events(self, urls: list[str], day: dt.date) -> list[dict]:
        """Events for one day from calendar subscription links (Google/Outlook 'secret address in iCal format')."""
        out = []
        now = time.time()
        cache = getattr(self, "_ics", {})
        self._ics = cache
        for url in urls or []:
            try:
                hit = cache.get(url)
                if not hit or now - hit[0] > 900:
                    hit = (now, _get(url.replace("webcal://", "https://"), timeout=10).decode("utf-8", "ignore"))
                    cache[url] = hit
                out += parse_ics(hit[1], day)
            except Exception:
                continue
        return out

    # ---------------------------------------------------------------- news, scores, translation
    def news(self, n: int = 5) -> list[str]:
        for url in NEWS_FEEDS:
            try:
                root = _ET.fromstring(_get(url))
                titles = [_html.unescape((i.findtext("title") or "").strip()) for i in root.iter("item")]
                titles = [re.sub(r"\s+", " ", t) for t in titles if t]
                if titles:
                    return titles[:n]
            except Exception:
                continue
        return []

    def score(self, team: str | None) -> str | None:
        def name_of(c):
            return c.get("team", {}).get("shortDisplayName") or c.get("team", {}).get("displayName", "")
        best = None
        for lg in SCORE_LEAGUES:
            try:
                data = _json.loads(_get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/scoreboard"))
            except Exception:
                continue
            for ev in data.get("events", []):
                comp = (ev.get("competitions") or [{}])[0]
                teams = comp.get("competitors", [])
                names = [tr.fold(name_of(c)) for c in teams]
                if team and not any(tr.fold(team).split()[0] in n for n in names):
                    continue
                st = ev.get("status", {}).get("type", {})
                home = next((c for c in teams if c.get("homeAway") == "home"), teams[0] if teams else {})
                away = next((c for c in teams if c.get("homeAway") == "away"), teams[-1] if teams else {})
                line = f"{name_of(home)} {home.get('score', '')} - {away.get('score', '')} {name_of(away)}"
                state = st.get("state")
                if state == "pre":
                    when = dt.datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone()
                    text = f"{name_of(home)} - {name_of(away)} maçı {when.strftime('%d.%m %H:%M')}'de."
                elif state == "in":
                    text = f"Maç devam ediyor: {line}, {st.get('shortDetail', '')}."
                else:
                    text = f"Maç bitti: {line}."
                if not team:
                    best = (best or []) + [line]
                    continue
                return text
        if best:
            return "Bugünkü maçlar: " + "; ".join(best[:5]) + "."
        return None

    def translate(self, text: str, target: str) -> str | None:
        src = "tr" if target != "tr" else "en"
        try:
            j = _json.loads(_get("https://api.mymemory.translated.net/get?q=" + urllib.parse.quote(text) +
                                 f"&langpair={src}|{target}"))
            out = _html.unescape(j.get("responseData", {}).get("translatedText") or "")
            if out and "MYMEMORY WARNING" not in out.upper():
                return out
        except Exception:
            pass
        try:
            j = _json.loads(_get("https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=" + target +
                                 "&dt=t&q=" + urllib.parse.quote(text)))
            return "".join(p[0] for p in j[0] if p and p[0])
        except Exception:
            return None

    # ---------------------------------------------------------------- system
    def system_info(self) -> dict | None:
        try:
            import psutil
        except ImportError:
            return None
        vm = psutil.virtual_memory()
        try:
            du = psutil.disk_usage("C:\\" if IS_WINDOWS else "/")
            free = du.free / 1e9
        except Exception:
            free = 0.0
        info = {"cpu": int(psutil.cpu_percent(interval=0.6)), "ram": int(vm.percent), "ram_free": vm.available / 1e9,
                "disk_free": free}
        b = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
        if b:
            left = None if b.secsleft in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN) else int(b.secsleft)
            info["battery"] = {"percent": int(b.percent), "plugged": bool(b.power_plugged), "left": left}
        procs = {}
        for p in psutil.process_iter(["name", "memory_info"]):
            try:
                n = (p.info["name"] or "").replace(".exe", "")
                if n.lower() in ("system idle process", "system", "registry", "memcompression", ""):
                    continue
                procs[n] = procs.get(n, 0) + (p.info["memory_info"].rss if p.info["memory_info"] else 0)
            except Exception:
                continue
        info["top"] = [{"name": n, "mem": m} for n, m in sorted(procs.items(), key=lambda x: -x[1])[:5]]
        return info

    def speed_test(self) -> dict | None:
        try:
            t0 = time.time()
            _get("https://speed.cloudflare.com/__down?bytes=1000", timeout=6)
            ping = (time.time() - t0) * 1000
            size = 25_000_000
            t0 = time.time()
            data = _get(f"https://speed.cloudflare.com/__down?bytes={size}", timeout=40)
            secs = max(0.05, time.time() - t0)
            return {"mbps": len(data) * 8 / secs / 1e6, "ping": ping}
        except Exception:
            return None

    def radio(self, kind: str, on: bool):
        """Turn Wi-Fi or Bluetooth on/off. True when done, 'settings' when the settings page was opened instead."""
        try:
            import asyncio
            from winrt.windows.devices.radios import Radio, RadioKind, RadioState  # type: ignore

            async def go():
                await Radio.request_access_async()
                want = RadioKind.WI_FI if kind == "wifi" else RadioKind.BLUETOOTH
                done = False
                for r in await Radio.get_radios_async():
                    if r.kind == want:
                        res = await r.set_state_async(RadioState.ON if on else RadioState.OFF)
                        done = done or int(res) == 1  # RadioAccessStatus.ALLOWED
                return done
            loop = asyncio.new_event_loop()
            try:
                if loop.run_until_complete(go()):
                    return True
            finally:
                loop.close()
        except Exception:
            pass
        return "settings" if self.open_settings(kind) else False

    def dark_mode(self, on: bool) -> bool:
        if not IS_WINDOWS:
            return False
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                               r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", 0, winreg.KEY_SET_VALUE)
            for name in ("AppsUseLightTheme", "SystemUsesLightTheme"):
                winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, 0 if on else 1)
            winreg.CloseKey(k)
            import ctypes  # tell open windows the theme changed
            ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "ImmersiveColorSet", 2, 500, None)
            return True
        except Exception:
            return False

    def open_settings(self, which: str) -> bool:
        return self._start(SETTINGS_PAGES.get(which, "ms-settings:"))

    # ---------------------------------------------------------------- smart home and messages
    def home_devices(self) -> list[dict]:
        from .home import Home
        cfg = getattr(self, "home_cfg", {})
        hit = getattr(self, "_home_cache", None)
        if hit and time.time() - hit[0] < 60 and hit[2] == json.dumps(cfg, sort_keys=True):
            return hit[1]
        devs = Home(cfg).devices()
        self._home_cache = (time.time(), devs, json.dumps(cfg, sort_keys=True))
        return devs

    def home_set(self, ids, on=None, bri=None, color=None, temp=None) -> int:
        from .home import Home
        return Home(getattr(self, "home_cfg", {})).set(ids, on, bri, color, temp)

    def draft_whatsapp(self, phone: str, text: str) -> bool:
        num = re.sub(r"\D", "", phone)
        if num.startswith("0"):
            num = "90" + num[1:]
        q = urllib.parse.quote(text)
        # the WhatsApp app if it is installed, else WhatsApp Web; either way you press send
        return self._start(f"whatsapp://send?phone={num}&text={q}") or self.open_url(f"https://wa.me/{num}?text={q}")

    def draft_mail(self, address: str, text: str) -> bool:
        subject = text[:60] + ("…" if len(text) > 60 else "")
        return self._start(f"mailto:{address}?subject={urllib.parse.quote(subject)}&body={urllib.parse.quote(text)}")

    # ---------------------------------------------------------------- the AI on this PC (Ollama)
    def local_chat(self, tag: str, name: str, persona: str, history: list, text: str, image: str | None = None,
                   agent: bool = True) -> str | None:
        from .ai import LocalAI, system_prompt
        if not hasattr(self, "_local"):
            self._local = LocalAI()
        imgs = [_b64_image(image)] if image else None
        return self._local.chat(tag, system_prompt(name, persona, agent and not image), history, text, images=imgs)

    def read_text(self, path: str) -> str:
        from .docs import extract_text
        return extract_text(path)

    # ---------------------------------------------------------------- Gemini (only with your own key)
    def gemini(self, key: str, model: str, text: str, name: str, persona: str, image: str | None = None,
               history: list | None = None, agent: bool = True) -> str | None:
        from .ai import system_prompt
        system = system_prompt(name, persona, agent and not image)
        parts = [{"text": text}]
        if image:
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": _b64_image(image)}})
        contents = [{"role": "user" if h["role"] == "user" else "model", "parts": [{"text": h["content"]}]}
                    for h in (history or [])[-8:]]
        body = _json.dumps({"systemInstruction": {"parts": [{"text": system}]},
                            "contents": contents + [{"role": "user", "parts": parts}],
                            "generationConfig": {"maxOutputTokens": 400, "temperature": 0.7}}).encode()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            req = _ur.Request(url, data=body, headers={"Content-Type": "application/json", "x-goog-api-key": key})
            with _ur.urlopen(req, timeout=20) as r:
                j = _json.loads(r.read())
            parts = j["candidates"][0]["content"]["parts"]
            return " ".join(p.get("text", "") for p in parts).strip() or None
        except Exception:
            return None


def _b64_image(path: str) -> str:
    """A screenshot as base64 JPEG, at most 1600 px wide (small enough for a local model)."""
    import base64
    try:
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
        from PySide6.QtGui import QImage
        img = QImage(path)
        if img.width() > 1600:
            img = img.scaledToWidth(1600, Qt.SmoothTransformation)
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly)
        img.save(buf, "JPEG", 85)
        return base64.b64encode(bytes(ba)).decode()
    except Exception:
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode()


def parse_ics(text: str, day: dt.date) -> list[dict]:
    """Events on `day` from an iCalendar file (single events plus simple daily/weekly/yearly repeats)."""
    text = re.sub(r"\r?\n[ \t]", "", text)  # unfold long lines
    out = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, re.S):
        props = {}
        for line in block.strip().splitlines():
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            props.setdefault(k.split(";")[0].upper(), (k, v.strip()))
        if "DTSTART" not in props:
            continue
        k, v = props["DTSTART"]
        all_day = "VALUE=DATE" in k or len(v) == 8
        try:
            if all_day:
                start = dt.datetime.strptime(v[:8], "%Y%m%d")
            elif v.endswith("Z"):
                start = dt.datetime.strptime(v, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc).astimezone().replace(tzinfo=None)
            else:
                start = dt.datetime.strptime(v[:15], "%Y%m%dT%H%M%S")
        except ValueError:
            continue
        title = props.get("SUMMARY", ("", "Etkinlik"))[1].replace("\\,", ",").replace("\\;", ";").replace("\\n", " ")
        rule = props.get("RRULE", ("", ""))[1]
        hit = start.date() == day
        if rule and start.date() <= day:
            r = dict(p.split("=", 1) for p in rule.split(";") if "=" in p)
            until = r.get("UNTIL")
            if until:
                try:
                    if day > dt.datetime.strptime(until[:8], "%Y%m%d").date():
                        r = {}
                except ValueError:
                    pass
            freq, every = r.get("FREQ"), int(r.get("INTERVAL", "1") or 1)
            delta = (day - start.date()).days
            if freq == "DAILY":
                hit = delta % every == 0
            elif freq == "WEEKLY":
                days = r.get("BYDAY")
                codes = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
                ok_day = (codes[day.weekday()] in days.split(",")) if days else day.weekday() == start.weekday()
                hit = ok_day and (delta // 7) % every == 0
            elif freq == "MONTHLY":
                hit = day.day == start.day
            elif freq == "YEARLY":
                hit = (day.month, day.day) == (start.month, start.day)
        if hit:
            when = dt.datetime.combine(day, start.time())
            out.append({"sort": when, "time": "" if all_day else start.strftime("%H:%M"), "title": title})
    return out


class Device(BaseDevice, MoreDevice):
    """Everything Hexora can do on the PC."""
