"""The PC's installed apps (Start menu), so the phone can open them."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import threading

SKIP = ("uninstall", "kaldır", "readme", "help", "yardım", "website", "web site", "manual", "documentation",
        "release notes", "license", "lisans", "changelog")


def _start_menu_dirs() -> list[str]:
    return [os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "Microsoft", "Windows", "Start Menu", "Programs"),
            os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs")]


def _id(text: str) -> str:
    return hashlib.sha1(text.lower().encode("utf-8")).hexdigest()[:10]


class AppList:
    def __init__(self):
        self.items: list[dict] = []   # {id, name, path?, aumid?}
        self.by_id: dict[str, dict] = {}
        self.ready = threading.Event()

    def load_async(self, done=None) -> None:
        def work():
            try:
                self.items = self._scan()
                self.by_id = {a["id"]: a for a in self.items}
            finally:
                self.ready.set()
                if done:
                    done()
        threading.Thread(target=work, daemon=True, name="hexora-apps").start()

    def _scan(self) -> list[dict]:
        found: dict[str, dict] = {}
        for base in _start_menu_dirs():
            for root, _dirs, files in os.walk(base):
                for f in files:
                    stem, ext = os.path.splitext(f)
                    if ext.lower() not in (".lnk", ".url") or any(s in stem.lower() for s in SKIP):
                        continue
                    key = stem.lower()
                    if key not in found:
                        found[key] = {"id": _id(stem), "name": stem, "path": os.path.join(root, f)}
        # Store apps (Spotify, WhatsApp…) have no shortcut file; Get-StartApps lists them too.
        if sys.platform == "win32":
            try:
                r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                                    "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress"],
                                   capture_output=True, timeout=20, creationflags=0x08000000)
                data = json.loads(r.stdout.decode("utf-8", "replace") or "[]")
                if isinstance(data, dict):
                    data = [data]
                for a in data:
                    name, aumid = str(a.get("Name") or ""), str(a.get("AppID") or "")
                    if not name or any(s in name.lower() for s in SKIP):
                        continue
                    if name.lower() in found:
                        found[name.lower()].setdefault("aumid", aumid)
                    elif "!" in aumid or aumid.count(".") >= 2:
                        found[name.lower()] = {"id": _id(name), "name": name, "aumid": aumid}
            except Exception:
                pass
        return sorted(found.values(), key=lambda a: a["name"].lower())

    def public(self) -> list[dict]:
        return [{"id": a["id"], "name": a["name"]} for a in self.items]

    def launch(self, app_id: str) -> bool:
        a = self.by_id.get(app_id)
        if not a or sys.platform != "win32":
            return False
        try:
            if a.get("path") and os.path.exists(a["path"]):
                os.startfile(a["path"])  # type: ignore[attr-defined]
            elif a.get("aumid"):
                subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + a["aumid"]], creationflags=0x08000000)
            else:
                return False
            return True
        except OSError:
            return False

    def find(self, name: str) -> dict | None:
        """Best match for a spoken/typed app name."""
        n = name.lower().strip()
        if not n:
            return None
        for a in self.items:
            if a["name"].lower() == n:
                return a
        for a in self.items:
            if a["name"].lower().startswith(n):
                return a
        for a in self.items:
            if n in a["name"].lower():
                return a
        return None
