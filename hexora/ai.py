"""A free AI that runs on the user's own PC, through Ollama (https://ollama.com).

Hexora can install Ollama by itself (winget, or Ollama's own installer), download a model that suits
the PC's memory, and talk to it at http://127.0.0.1:11434. Nothing leaves the PC and nobody's API
key is needed, so the program can be given to anyone.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

IS_WINDOWS = sys.platform == "win32"
BASE = "http://127.0.0.1:11434"
NO_WINDOW = 0x08000000

# (id, name, model tag, download size GB, memory it wants GB, one line)
MODELS = [
    ("light", "Hafif", "gemma3:1b", 0.8, 4, "Her bilgisayarda çalışır; kısa ve basit cevaplar."),
    ("balanced", "Dengeli", "gemma3:4b", 3.3, 8, "Çoğu bilgisayar için en iyisi; Türkçesi iyi."),
    ("strong", "Güçlü", "gemma4:e4b", 6.6, 16, "En akıllı cevaplar; 16 GB bellek ve tercihen ekran kartı ister."),
]


def ram_gb() -> float:
    try:
        import psutil
        return psutil.virtual_memory().total / 1024 ** 3
    except Exception:
        return 8.0


def suggested() -> str:
    """The model size that fits this PC."""
    gb = ram_gb()
    if gb >= 15.5:
        return "balanced"  # strong only on request: it is slow without a graphics card
    if gb >= 7.5:
        return "balanced"
    return "light"


def tag_for(model_id: str) -> str:
    return next((m[2] for m in MODELS if m[0] == model_id), model_id)


def _req(path: str, body: dict | None = None, timeout: float = 5):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=timeout)


class LocalAI:
    def __init__(self):
        self.status = ""

    # ---------------------------------------------------------------- state
    def running(self) -> bool:
        try:
            with _req("/api/version", timeout=1.5) as r:
                return r.status == 200
        except Exception:
            return False

    @staticmethod
    def exe() -> str | None:
        found = shutil.which("ollama")
        if found:
            return found
        for p in (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe"),
                  os.path.join(os.environ.get("ProgramFiles", ""), "Ollama", "ollama.exe")):
            if p and os.path.exists(p):
                return p
        return None

    def installed(self) -> bool:
        return self.exe() is not None or self.running()

    def models(self) -> list[str]:
        try:
            with _req("/api/tags", timeout=3) as r:
                return [m["name"] for m in json.loads(r.read()).get("models", [])]
        except Exception:
            return []

    def has(self, tag: str) -> bool:
        names = self.models()
        return tag in names or (":" not in tag and f"{tag}:latest" in names)

    def start(self, wait: float = 20) -> bool:
        """Start Ollama's background service if it is installed but not running."""
        if self.running():
            return True
        exe = self.exe()
        if not exe:
            return False
        try:
            subprocess.Popen([exe, "serve"], creationflags=NO_WINDOW if IS_WINDOWS else 0,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return False
        end = time.time() + wait
        while time.time() < end:
            if self.running():
                return True
            time.sleep(0.5)
        return False

    # ---------------------------------------------------------------- setting up
    def install(self, progress=lambda text, frac: None) -> bool:
        """Install Ollama for this user: winget if Windows has it, else Ollama's own installer."""
        if self.installed():
            return self.start()
        if not IS_WINDOWS:
            return False
        progress("Ollama kuruluyor…", -1)
        if shutil.which("winget"):
            try:
                r = subprocess.run(["winget", "install", "--id", "Ollama.Ollama", "-e", "--silent",
                                    "--accept-package-agreements", "--accept-source-agreements"],
                                   capture_output=True, timeout=900, creationflags=NO_WINDOW)
                if r.returncode == 0 or self.exe():
                    return self.start(60)
            except Exception:
                pass
        # Ollama's own installer, downloaded to a temporary folder
        path = os.path.join(tempfile.gettempdir(), "OllamaSetup.exe")
        try:
            req = urllib.request.Request("https://ollama.com/download/OllamaSetup.exe",
                                         headers={"User-Agent": "Hexora/2.0"})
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
                        progress(f"Ollama indiriliyor… %{done * 100 // total}", done / total)
            progress("Ollama kuruluyor…", -1)
            subprocess.run([path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"], timeout=900)
        except Exception as e:
            self.status = str(e)[:120]
            return False
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        return self.start(60)

    def pull(self, tag: str, progress=lambda text, frac: None) -> bool:
        """Download a model (shows progress). Safe to call again: Ollama resumes."""
        if not self.start():
            return False
        try:
            req = urllib.request.Request(BASE + "/api/pull", data=json.dumps({"model": tag, "stream": True}).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=3600) as r:
                for line in r:
                    if not line.strip():
                        continue
                    j = json.loads(line)
                    if j.get("error"):
                        self.status = j["error"][:120]
                        return False
                    total, done = j.get("total"), j.get("completed")
                    if total and done is not None:
                        progress(f"Model indiriliyor… %{int(done * 100 / total)}", done / total)
                    elif j.get("status"):
                        progress("Model hazırlanıyor…", -1)
            return self.has(tag)
        except Exception as e:
            self.status = str(e)[:120]
            return False

    # ---------------------------------------------------------------- talking
    def chat(self, tag: str, system: str, history: list[dict], text: str, timeout: float = 120,
             images: list[str] | None = None) -> str | None:
        """images: base64 PNG/JPEG pictures for models that can see (Gemma 3 4B+, Gemma 4)."""
        if not self.running() and not self.start():
            return None
        user = {"role": "user", "content": text}
        if images:
            user["images"] = images
        msgs = [{"role": "system", "content": system}] + history[-8:] + [user]
        body = {"model": tag, "messages": msgs, "stream": False, "keep_alive": "15m", "think": False,
                "options": {"num_predict": 320, "temperature": 0.6}}
        try:
            with _req("/api/chat", body, timeout=timeout) as r:
                out = json.loads(r.read()).get("message", {}).get("content", "")
        except Exception as e:
            if "think" in str(e).lower():  # an older Ollama that doesn't know the 'think' switch
                body.pop("think", None)
                try:
                    with _req("/api/chat", body, timeout=timeout) as r:
                        out = json.loads(r.read()).get("message", {}).get("content", "")
                except Exception:
                    return None
            else:
                self.status = str(e)[:120]
                return None
        import re
        out = re.sub(r"<think>.*?</think>", "", out, flags=re.S)  # some models think out loud first
        out = re.sub(r"(?m)^\s*[-*]\s+", "", out)
        out = re.sub(r"[*#_`]+", "", out).strip()                  # it's going to be read aloud
        return out or None

    def warm(self, tag: str):
        """Load the model into memory in the background so the first answer is quick."""
        import threading

        def go():
            try:
                if self.start():
                    _req("/api/generate", {"model": tag, "prompt": "", "keep_alive": "15m"}, timeout=120).read()
            except Exception:
                pass
        threading.Thread(target=go, daemon=True, name="hexora-ai-warm").start()


AGENT = (" Bilgisayarda bir iş yapmak gerekiyorsa (program açmak, ses, müzik, dosya açmak, hatırlatıcı, takvim, "
         "arama vb.) cevap yerine her satıra bir tane olacak şekilde, en fazla 3 satır yaz: 'KOMUT: <Hexora'ya söylenecek kısa "
         "Türkçe komut>'. Örnekler: 'KOMUT: spotify aç', 'KOMUT: sesi yüzde 30 yap', 'KOMUT: yarın 9'da toplantıyı "
         "hatırlat', 'KOMUT: youtube'da lofi müzik ara', 'KOMUT: indirilenler klasörünü aç'. İş gerekmiyorsa normal cevap ver.")


def system_prompt(name: str, persona: str, agent: bool = True) -> str:
    style = {"ciddi": "resmi ve kısa", "kanka": "samimi, esprili ve 'kanka' diye hitap eden ama kısa"}.get(
        persona, "sıcak, doğal ve kısa")
    return (f"Sen Hexora adında, Türkçe konuşan bir bilgisayar asistanısın. Her zaman Türkçe cevap ver. "
            f"Cevapların {style} olsun; sesli okunacağı için en fazla üç cümle yaz, madde işareti, başlık ve emoji "
            "kullanma. Bilmediğin güncel bilgileri (haber, fiyat, skor) uydurma; bilmediğini söyle."
            + (f" Kullanıcının adı {name}." if name else "") + (AGENT if agent else ""))
