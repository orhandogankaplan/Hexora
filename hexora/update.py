"""Updates: Hexora looks at its GitHub releases once a day and can install a newer version itself.

The installed program (Hexora-Kurulum.exe) is updated by downloading the new installer and running it
quietly; it closes Hexora, replaces the files and starts it again. A copy run from source is shown the
release page instead.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import urllib.request

REPO = "orhandogankaplan/Hexora"


def parse(v: str) -> tuple:
    nums = [int(x) for x in "".join(ch if ch.isdigit() or ch == "." else " " for ch in v).split()[0].split(".") if x.isdigit()] \
        if any(ch.isdigit() for ch in v) else [0]
    return tuple((nums + [0, 0, 0])[:3])


def newer(latest: str, current: str) -> bool:
    return parse(latest) > parse(current)


def check(current: str, timeout: float = 8) -> dict | None:
    """{'version', 'notes', 'page', 'installer'} if a newer release exists, else None."""
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                 headers={"User-Agent": "Hexora", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        j = json.loads(r.read())
    tag = j.get("tag_name", "")
    if not tag or not newer(tag, current):
        return None
    installer = next((a["browser_download_url"] for a in j.get("assets", [])
                      if a["name"].lower().endswith(".exe") and "kurulum" in a["name"].lower()), None)
    return {"version": tag.lstrip("v"), "notes": (j.get("body") or "")[:600], "page": j.get("html_url", ""),
            "installer": installer}


def frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def install(info: dict, progress=lambda frac: None) -> bool:
    """Download the new installer and start it quietly; the caller then quits Hexora."""
    url = info.get("installer")
    if not url or not frozen():
        return False
    path = os.path.join(tempfile.gettempdir(), f"Hexora-Kurulum-{info['version']}.exe")
    req = urllib.request.Request(url, headers={"User-Agent": "Hexora"})
    with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if total:
                progress(done / total)
    # /SILENT shows only a progress bar; Inno Setup closes Hexora, updates it and the [Run] entry opens it again
    subprocess.Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS", "/NORESTART"])
    return True
