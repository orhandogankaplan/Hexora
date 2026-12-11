"""Hexora's voice.

Three ways to speak, best first:
  - "natural": Microsoft's neural Turkish voices (Emel, Ahmet) through edge-tts: free, no key, needs internet
  - "eleven":  your ElevenLabs voice, if you put your own key in the settings
  - "windows": the voice built into Windows (offline; Turkish if a Turkish voice is installed)
Whichever fails, the next one takes over, so Hexora always answers.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

import numpy as np

IS_WINDOWS = sys.platform == "win32"
VOICES = {"emel": "tr-TR-EmelNeural", "ahmet": "tr-TR-AhmetNeural"}
VOICES_EN = {"emel": "en-US-AvaNeural", "ahmet": "en-US-AndrewNeural"}


def decode(mp3: bytes) -> tuple[np.ndarray, int]:
    import soundfile as sf
    data, sr = sf.read(io.BytesIO(mp3), dtype="float32", always_2d=False)
    if data.ndim == 2:
        data = data.mean(axis=1)
    return data.astype(np.float32), sr


def edge_mp3(text: str, voice: str, rate: int = 0) -> bytes:
    import edge_tts

    async def run():
        out = bytearray()
        com = edge_tts.Communicate(text, voice, rate=f"{rate:+d}%")
        async for chunk in com.stream():
            if chunk.get("type") == "audio":
                out += chunk["data"]
        return bytes(out)
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(asyncio.wait_for(run(), 12))
    finally:
        loop.close()


def eleven_mp3(text: str, key: str, voice_id: str, lang: str = "tr") -> bytes:
    body = json.dumps({"text": text, "model_id": "eleven_flash_v2_5", "language_code": lang}).encode()
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128", data=body,
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read()


def eleven_voices(key: str) -> list[tuple[str, str]]:
    req = urllib.request.Request("https://api.elevenlabs.io/v1/voices", headers={"xi-api-key": key})
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.loads(r.read().decode())
    return [(v["voice_id"], v["name"]) for v in data.get("voices", [])]


def wav_bytes(x: np.ndarray, sr: int) -> bytes:
    """Float samples (-1..1) as a 16-bit mono WAV file."""
    import io
    import wave
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm)
    return buf.getvalue()


def record(seconds: float, sr: int = 22050, device=None, level=lambda v: None) -> np.ndarray:
    """Record from the microphone (for the voice clone sample)."""
    import sounddevice as sd
    frames: list[np.ndarray] = []

    def cb(indata, _n, _t, _s):
        frames.append(indata[:, 0].copy())
        level(float(np.sqrt(np.mean(indata[:, 0] ** 2))))
    with sd.InputStream(samplerate=sr, channels=1, dtype="float32", device=device, callback=cb):
        sd.sleep(int(seconds * 1000))
    return np.concatenate(frames) if frames else np.zeros(0, np.float32)


def eleven_clone(key: str, name: str, samples: list[tuple[str, bytes]]) -> str:
    """Make an ElevenLabs instant voice clone from recordings; returns the new voice id.
    samples: (file name, file bytes). Needs a paid ElevenLabs plan (Starter or above)."""
    import uuid
    boundary = "----hexora" + uuid.uuid4().hex
    parts = []

    def field(n, v):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{n}"\r\n\r\n{v}\r\n'.encode())
    field("name", name)
    field("description", "Hexora ile kaydedildi")
    field("remove_background_noise", "true")
    for fname, data in samples:
        ext = fname.rsplit(".", 1)[-1].lower()
        ctype = {"mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/mp4", "ogg": "audio/ogg"}.get(ext, "application/octet-stream")
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="files"; filename="{os.path.basename(fname)}"\r\n'
                     f"Content-Type: {ctype}\r\n\r\n".encode() + data + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    req = urllib.request.Request("https://api.elevenlabs.io/v1/voices/add", data=b"".join(parts), method="POST",
                                 headers={"xi-api-key": key, "Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())["voice_id"]
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read()).get("detail", {})
            msg = detail.get("message") if isinstance(detail, dict) else str(detail)
        except Exception:
            msg = ""
        raise RuntimeError(msg or f"HTTP {e.code}") from None


class Mouth:
    def __init__(self, cache_dir: str, settings: dict):
        self.cache_dir = cache_dir
        self.s = settings
        self.level = 0.0
        self.speaking = False
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.last_error = ""
        os.makedirs(cache_dir, exist_ok=True)

    # ---------------------------------------------------------------- making the sound
    def mp3(self, text: str) -> bytes | None:
        """The answer as an mp3 (for the phone, and for playing here). None if only Windows' voice works."""
        engine = self.s.get("voice_engine", "natural")
        en = self.s.get("lang", "tr") == "en"
        key = hashlib.sha1(f"{engine}|{en}|{self.s.get('voice')}|{self.s.get('voice_rate', 0)}|"
                           f"{self.s.get('eleven_voice')}|{text}".encode()).hexdigest()[:20]
        path = os.path.join(self.cache_dir, key + ".mp3")
        if os.path.exists(path):
            with open(path, "rb") as f:
                return f.read()
        data = None
        order = {"eleven": ["eleven", "natural"], "natural": ["natural"], "windows": []}.get(engine, ["natural"])
        for e in order:
            try:
                if e == "eleven" and self.s.get("eleven_key") and self.s.get("eleven_voice"):
                    data = eleven_mp3(text, self.s["eleven_key"], self.s["eleven_voice"], "en" if en else "tr")
                elif e == "natural":
                    table = VOICES_EN if en else VOICES
                    data = edge_mp3(text, table.get(self.s.get("voice", "emel"), table["emel"]),
                                    int(self.s.get("voice_rate", 0)))
            except Exception as ex:
                self.last_error = str(ex)[:120]
                data = None
            if data:
                break
        if data and len(text) < 120:  # short, common answers ("Tamam.") are kept for next time
            try:
                with open(path, "wb") as f:
                    f.write(data)
                self._trim_cache()
            except OSError:
                pass
        return data

    def _trim_cache(self):
        files = sorted((os.path.join(self.cache_dir, n) for n in os.listdir(self.cache_dir)), key=os.path.getmtime)
        for p in files[:-300]:
            try:
                os.remove(p)
            except OSError:
                pass

    # ---------------------------------------------------------------- speaking here
    def say(self, text: str, done=lambda: None) -> None:
        """Speak on this PC (in the background). done() runs when finished."""
        def work():
            with self._lock:
                self._stop.clear()
                self.speaking = True
                try:
                    mp3 = self.mp3(text) if self.s.get("voice_engine", "natural") != "windows" else None
                    if mp3:
                        x, sr = decode(mp3)
                        self.play(x, sr)
                    else:
                        self._sapi(text)
                except Exception as e:
                    self.last_error = str(e)[:120]
                    try:
                        self._sapi(text)
                    except Exception:
                        pass
                finally:
                    self.speaking = False
                    self.level = 0.0
                    done()
        threading.Thread(target=work, name="hexora-voice", daemon=True).start()

    def stop(self):
        self._stop.set()

    def play(self, x: np.ndarray, sr: int, volume: float = 1.0) -> None:
        """Play samples, keeping `level` up to date for the animation. Blocks until done (or stop())."""
        import sounddevice as sd
        x = (x * volume).astype(np.float32)
        pos = [0]
        block = int(sr * 0.02)
        finished = threading.Event()

        def cb(out, frames, _t, _s):
            if self._stop.is_set():
                out.fill(0)
                raise sd.CallbackStop
            chunk = x[pos[0]:pos[0] + frames]
            out[:len(chunk), 0] = chunk
            out[len(chunk):, 0] = 0
            self.level = float(np.sqrt(np.mean(chunk * chunk))) * 3 if len(chunk) else 0.0
            pos[0] += frames
            if pos[0] >= len(x):
                raise sd.CallbackStop

        with sd.OutputStream(samplerate=sr, channels=1, dtype="float32", blocksize=block, callback=cb,
                             finished_callback=finished.set):
            finished.wait(len(x) / sr + 2)

    def beep(self, x: np.ndarray, sr: int = 48000):
        threading.Thread(target=lambda: self._safe_play(x, sr), daemon=True).start()

    def _safe_play(self, x, sr):
        try:
            import sounddevice as sd
            sd.play(x * float(self.s.get("beep_volume", 0.6)), sr)
        except Exception:
            pass

    # ---------------------------------------------------------------- Windows' own voice
    def _sapi(self, text: str):
        if not IS_WINDOWS:
            time.sleep(min(4, 0.06 * len(text)))
            return
        import comtypes.client
        comtypes.CoInitialize()
        try:
            v = comtypes.client.CreateObject("SAPI.SpVoice")
            for tok in v.GetVoices():
                desc = tok.GetDescription()
                want = ("English", "en-US", "Zira", "David") if self.s.get("lang", "tr") == "en" else ("Turk", "Tolga", "tr-TR")
                if any(w in desc for w in want):
                    v.Voice = tok
                    break
            v.Rate = int(self.s.get("voice_rate", 0)) // 10
            v.Speak(text, 1)  # async, so it can be stopped
            while not v.WaitUntilDone(50):
                self.level = 0.3 + 0.2 * np.sin(time.time() * 18)
                if self._stop.is_set():
                    v.Speak("", 2)  # purge
                    break
        finally:
            comtypes.CoUninitialize()
