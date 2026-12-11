"""Hexora's ears: the microphone, the wake word and speech-to-text, all on this PC (Vosk, no internet).

States: "sleep" (only the wake word is listened for), "listen" (a whole sentence is written down),
"busy" (the answer is being worked out / spoken; the microphone is ignored so Hexora doesn't hear itself).
"""

from __future__ import annotations

import json
import os
import queue
import shutil
import threading
import time
import urllib.request
import zipfile

import numpy as np

MODEL_NAMES = {"tr": "vosk-model-small-tr-0.3", "en": "vosk-model-small-en-us-0.15"}
LANG = "tr"          # the language Hexora listens in; the app sets it ("tr" or "en")
RATE = 16000


def model_name(lang: str | None = None) -> str:
    return MODEL_NAMES.get(lang or LANG, MODEL_NAMES["tr"])


def model_dir(root: str, lang: str | None = None) -> str:
    return os.path.join(root, "models", model_name(lang))


def model_ready(root: str, lang: str | None = None) -> bool:
    d = model_dir(root, lang)
    return os.path.isdir(os.path.join(d, "am")) or os.path.isfile(os.path.join(d, "final.mdl"))


def download_model(root: str, progress=lambda done, total: None, lang: str | None = None) -> str:
    """Download and unpack the speech model for the language (about 35-40 MB) once."""
    dest = model_dir(root, lang)
    if model_ready(root, lang):
        return dest
    os.makedirs(os.path.join(root, "models"), exist_ok=True)
    name = model_name(lang)
    tmp = os.path.join(root, "models", name + ".zip.part")
    req = urllib.request.Request(f"https://alphacephei.com/vosk/models/{name}.zip", headers={"User-Agent": "Hexora/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            progress(done, total)
    with zipfile.ZipFile(tmp) as z:
        base = os.path.realpath(os.path.join(root, "models"))
        for m in z.infolist():
            target = os.path.realpath(os.path.join(base, m.filename))
            if os.path.commonpath([target, base]) != base:
                continue
            z.extract(m, base)
    os.remove(tmp)
    if not model_ready(root, lang):
        shutil.rmtree(dest, ignore_errors=True)
        raise RuntimeError("model archive was incomplete")
    return dest


HEY = ("hey", "hay", "hey'", "ey", "hei")

# Everyday words for the wake listener to fall back on. With only "hey hexora" in its vocabulary a
# small recognizer turns a cough or a door into "hexora"; with these, noise and other speech land on
# an ordinary word instead and are ignored.
DISTRACTORS = """bir iki üç ve bu şu o ne var yok evet hayır tamam ben sen biz siz onlar çok az daha
şey gel git bak al ver yap et oldu olur şimdi sonra önce bugün yarın dün saat su çay kahve ekmek
anne baba abi abla kardeş tuba tura duman kuma luna hora kora zora nur hayat hey selam merhaba hadi haydi bakalım
kim nasıl neden niye nerede hangi bunu şunu onu ama fakat ile için gibi kadar değil mi mı mu mü
oyun müzik film telefon bilgisayar kapı pencere masa ev iş okul yol araba""".split()

DISTRACTORS_EN = """one two three and the this that it what yes no okay i you we they very more some come go look take
give make do now then before today tomorrow time water tea coffee bread mother father brother sister
sore aura tune two turner tina luna noon hey hi hello hay day say okay how why where which but with for like not
game music movie phone computer door window table home work school road car""".split()


# Made-up names are not in the speech models' dictionaries, so the models write them as the nearest
# real words. These are the ways "Hexora" comes out; the ones a model actually knows are used.
SOUNDALIKE = {
    "hexora": ["hexora", "heksora", "hek sora", "heks ora", "ek sora", "eksi ora", "hex ora",
               "hex aura", "hex sora", "heck sora", "hexa ra", "hex or a"],
}


def wake_spellings(word: str) -> list[str]:
    w = word.lower().strip()
    return list(dict.fromkeys([w] + SOUNDALIKE.get(w, [])))


def sound_key(text: str) -> str:
    """'Hek Sora' / 'hexora' / 'heksora' -> 'heksora': how it sounds, without spaces."""
    t = text.lower().replace("x", "ks").replace("ck", "k").replace("c", "k")
    t = "".join(ch for ch in t if ch.isalpha())
    return t.translate(str.maketrans("ıöüşçğâ", "iousçga"))


def _distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def wake_variants(word: str, spellings: list[str] | None = None) -> list[str]:
    """How the recognizer may write the wake phrase: always 'hey' + the word ('hey hexora', 'hay hek sora'...)."""
    return [f"{h} {s}" for s in (spellings or wake_spellings(word)) for h in HEY if "'" not in h]


class WakeJudge:
    """Decides whether a finished utterance really was 'Hey Hexora' and not noise or other speech.

    Checks, all of which must pass:
      - the words are exactly 'hey' then the wake word, as the last two words heard
      - the recognizer is sure about both (word confidence)
      - they were said like a phrase (not a 40 ms click, not stretched over 3 seconds)
      - the sound was clearly louder than the room
    """

    LEVELS = {"strict": 0.93, "normal": 0.85, "easy": 0.72}

    def __init__(self, word: str, sensitivity: str = "normal", fuzzy: bool | None = None):
        self.word = word.lower().strip()
        self.min_conf = self.LEVELS.get(sensitivity, 0.85)
        self.keys = {sound_key(s) for s in wake_spellings(self.word)}
        # Only for a made-up name: allow a slightly different spelling ('hep sora'). A real word like
        # 'tuna' gets no slack, because its near words ('tura', 'tuba') are exactly what must not wake.
        self.fuzzy = (self.word in SOUNDALIKE) if fuzzy is None else fuzzy
        self.slack = 0 if sensitivity == "strict" else 1 if sensitivity == "normal" else 2

    def matches(self, text: str) -> bool:
        k = sound_key(text)
        if k in self.keys:
            return True
        return self.fuzzy and len(k) >= 4 and min(_distance(k, t) for t in self.keys) <= self.slack

    def judge(self, result: dict, peak: float, floor: float) -> bool:
        words = result.get("result") or []
        for n in (1, 2, 3):             # the name may come out as one, two or three words
            if len(words) < n + 1:
                break
            h, tail = words[-n - 1], words[-n:]
            if h.get("word") not in HEY or not self.matches(" ".join(w.get("word", "") for w in tail)):
                continue
            if min([h.get("conf", 0)] + [w.get("conf", 0) for w in tail]) < self.min_conf:
                return False
            dur = float(tail[-1].get("end", 0)) - float(h.get("start", 0))
            if not 0.3 <= dur <= 1.8 + 0.3 * (n - 1):
                return False
            if float(tail[-1].get("end", 0)) - float(tail[0].get("start", 0)) < 0.12:
                return False
            return peak >= max(0.012, floor * 3.0)
        return False


class Ears:
    def __init__(self, root: str, settings: dict):
        self.root = root
        self.s = settings
        self.state = "off"
        self.level = 0.0
        self.error = ""
        self.on_state = lambda st: None
        self.on_partial = lambda text: None
        self.on_final = lambda text: None        # a full command (after the wake word or the hotkey)
        self.on_wake = lambda: None
        self._q: queue.Queue = queue.Queue(maxsize=200)
        self._stop = threading.Event()
        self._listen_until = 0.0
        self._heard_speech = False
        self._model = None
        self._thread = None
        self._stream = None
        self._busy_until = 0.0

    # ---------------------------------------------------------------- control
    def start(self) -> bool:
        if not model_ready(self.root):
            self.error = "model"
            return False
        try:
            import sounddevice as sd
            import vosk
            vosk.SetLogLevel(-1)
            if self._model is None:
                self._model = vosk.Model(model_dir(self.root))
            dev = self._device(sd)
            self._stream = sd.RawInputStream(samplerate=RATE, blocksize=1600, dtype="int16", channels=1,
                                             device=dev, callback=self._audio)
            self._stream.start()
        except Exception as e:
            self.error = str(e)
            self._stream = None
            return False
        self.error = ""
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="hexora-ears", daemon=True)
        self._thread.start()
        self._set("sleep")
        return True

    def stop(self):
        self._stop.set()
        s, self._stream = self._stream, None
        if s:
            try:
                s.stop()
                s.close()
            except Exception:
                pass
        self._set("off")

    def restart(self):
        self.stop()
        time.sleep(0.1)
        return self.start()

    def _device(self, sd):
        name = self.s.get("mic") or ""
        if not name:
            return None
        for i, d in enumerate(sd.query_devices()):
            if d["name"] == name and d["max_input_channels"] > 0:
                return i
        return None

    @staticmethod
    def microphones() -> list[str]:
        try:
            import sounddevice as sd
            apis = sd.query_hostapis()
            mme = next((i for i, a in enumerate(apis) if "MME" in a["name"]), None)
            out = []
            for d in sd.query_devices():
                if d["max_input_channels"] > 0 and (mme is None or d["hostapi"] == mme) and d["name"] not in out:
                    if "mapper" not in d["name"].lower():
                        out.append(d["name"])
            return out
        except Exception:
            return []

    def listen_now(self, follow_up: bool = False):
        """The hotkey or the orb was pressed (or Hexora just answered and waits for more): write down
        the next sentence."""
        if self.state in ("sleep", "busy") and self._stream is not None:
            self._busy_until = 0
            self.follow_up = follow_up
            self._begin_listening(5.0 if follow_up else 7.0)

    def busy(self, seconds: float = 30):
        """Ignore the microphone (Hexora is speaking) until done() or the time runs out."""
        self._busy_until = time.time() + seconds
        self._set("busy")

    def done(self):
        self._busy_until = time.time() + 0.35  # a moment for the room to go quiet after Hexora speaks
        threading.Timer(0.4, lambda: self._set("sleep") if self.state == "busy" else None).start()

    # ---------------------------------------------------------------- audio
    def _audio(self, data, frames, _t, _status):
        b = bytes(data)
        x = np.frombuffer(b, np.int16).astype(np.float32) / 32768
        lvl = float(np.sqrt(np.mean(x * x))) if len(x) else 0.0
        self.level = max(lvl, self.level * 0.8)
        try:
            self._q.put_nowait(b)
        except queue.Full:
            pass

    def _set(self, st: str):
        if st != self.state:
            self.state = st
            self.on_state(st)

    def _begin_listening(self, wait: float = 7.0):
        self._cmd = self._new_rec(None)
        self._buf = bytearray()
        self._listen_until = time.time() + wait
        self._heard_speech = False
        self._last_voice = time.time()
        self._set("listen")
        if not getattr(self, "follow_up", False):
            self.on_wake()

    def _vocab(self) -> set[str] | None:
        """The model's word list (so the wake word is only given to the grammar if the model knows it)."""
        if getattr(self, "_words", None) is None:
            self._words = set()
            for rel in ("graph/words.txt", "words.txt"):
                p = os.path.join(model_dir(self.root), rel)
                if os.path.isfile(p):
                    with open(p, encoding="utf-8", errors="ignore") as f:
                        self._words = {line.split()[0] for line in f if line.strip()}
                    break
        return self._words or None

    def _wake_grammar(self) -> list[str] | None:
        """Phrases for the wake listener (the wake phrase plus everyday words), or None if the model
        doesn't know the wake word (then the full recognizer listens, which costs more CPU)."""
        vocab = self._vocab()
        phrases = wake_variants(self.s.get("wake_word", "hexora"))
        extra = [w for w in (DISTRACTORS_EN if LANG == "en" else DISTRACTORS) + list(HEY) + [self.s.get("wake_word", "hexora")]]
        if vocab is not None:
            phrases = [p for p in phrases if all(w in vocab for w in p.split())]
            if not phrases:
                return None
            extra = [w for w in extra if w in vocab]
        return list(dict.fromkeys(phrases + extra))

    def wake_known(self) -> bool | None:
        """Does the model know the wake word? None if it can't be told (no word list in the model)."""
        vocab = self._vocab()
        if vocab is None:
            return None
        return any(all(w in vocab for w in s.split()) for s in wake_spellings(self.s.get("wake_word", "hexora")))

    def _new_rec(self, grammar: list[str] | None, words: bool = False):
        import vosk
        if grammar:
            rec = vosk.KaldiRecognizer(self._model, RATE, json.dumps(grammar + ["[unk]"], ensure_ascii=False))
        else:
            rec = vosk.KaldiRecognizer(self._model, RATE)
        rec.SetWords(words)
        return rec

    def _run(self):
        wake_on = self.s.get("wake", True)
        grammar = self._wake_grammar()
        fresh = lambda: self._new_rec(grammar, words=True)  # noqa: E731
        wake_rec = fresh() if wake_on else None
        judge = WakeJudge(self.s.get("wake_word", "hexora"), self.s.get("wake_sensitivity", "normal"))
        floor = 0.004    # how loud the room is when nobody talks (slowly follows the quiet moments)
        peak = 0.0       # loudest moment of the current utterance
        while not self._stop.is_set():
            try:
                b = self._q.get(timeout=0.2)
            except queue.Empty:
                b = None
            now = time.time()
            st = self.state
            if b:
                x = np.frombuffer(b, np.int16).astype(np.float32) / 32768
                rms = float(np.sqrt(np.mean(x * x))) if len(x) else 0.0
                peak = max(peak, rms)
                if rms < floor * 1.6 or rms < 0.003:
                    floor = floor * 0.97 + rms * 0.03
            if st == "busy":
                if now >= self._busy_until:
                    self._set("sleep")
                continue
            if st == "listen":
                if b:
                    self._buf += b
                    if self._cmd.AcceptWaveform(b):
                        text = json.loads(self._cmd.Result()).get("text", "").strip()
                        if text:
                            self._finish(text)
                            continue
                    else:
                        part = json.loads(self._cmd.PartialResult()).get("partial", "").strip()
                        if part:
                            if not self._heard_speech:
                                self._listen_until = now + 10  # they started talking: give them time
                            self._heard_speech = True
                            self.on_partial(part)
                if now > self._listen_until:
                    text = json.loads(self._cmd.FinalResult()).get("text", "").strip()
                    self._finish(text)
                continue
            if st == "sleep" and wake_rec is not None and b:
                # only a finished utterance counts: half-heard sounds never wake Hexora
                if wake_rec.AcceptWaveform(b):
                    res = json.loads(wake_rec.Result())
                    if judge.judge(res, peak, floor):
                        wake_rec = fresh()
                        self._begin_listening()
                    peak = 0.0

    def _finish(self, text: str):
        follow = getattr(self, "follow_up", False)
        self.follow_up = False
        if follow and not text:
            self._set("sleep")  # nobody said anything more: back to waiting, quietly
            return
        self.busy(30)
        if text and self.s.get("engine", "vosk").startswith("whisper"):
            better = self.whisper(bytes(getattr(self, "_buf", b"")))
            if better:
                text = better
        self.on_final(text)

    # ---------------------------------------------------------------- the better (heavier) recognizer
    def whisper(self, pcm: bytes) -> str:
        """Write the sentence down again with Whisper, which hears Turkish better (needs its model once)."""
        if len(pcm) < RATE * 2 * 0.4:
            return ""
        try:
            model = self._whisper_model()
            x = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
            segs, _info = model.transcribe(x, language=LANG, beam_size=3, vad_filter=True,
                                           condition_on_previous_text=False)
            return " ".join(s.text.strip() for s in segs).strip()
        except Exception as e:
            self.error = f"whisper: {e}"[:120]
            return ""

    def _whisper_model(self):
        size = self.s.get("engine", "whisper-base").split("-", 1)[-1]
        if getattr(self, "_wm", None) is None or self._wm_size != size:
            from faster_whisper import WhisperModel
            self._wm = WhisperModel(size, device="cpu", compute_type="int8",
                                    download_root=os.path.join(self.root, "models", "whisper"))
            self._wm_size = size
        return self._wm

    def prepare_whisper(self, done=lambda err: None):
        """Download and load the Whisper model in the background."""
        def work():
            try:
                self._whisper_model()
                done("")
            except Exception as e:
                done(str(e) or "indirilemedi")
        threading.Thread(target=work, daemon=True, name="hexora-whisper").start()


# ------------------------------------------------------------------ little sounds
def earcon(kind: str, sr: int = 48000) -> np.ndarray:
    """Short, soft tones: 'wake' (two rising notes), 'done', 'error', 'alarm'."""
    def tone(f, dur, amp=0.25):
        t = np.arange(int(sr * dur)) / sr
        env = np.minimum(1, t / 0.008) * np.exp(-t / (dur * 0.45))
        return (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t)) * env * amp

    def seq(notes):
        out = np.zeros(int(sr * (max(a + d for a, _, d in notes) + 0.05)), np.float32)
        for at, f, d in notes:
            x = tone(f, d)
            i = int(at * sr)
            out[i:i + len(x)] += x
        return out

    if kind == "wake":
        return seq([(0, 880, 0.12), (0.07, 1318.5, 0.18)])
    if kind == "done":
        return seq([(0, 1046.5, 0.1)]) * 0.6
    if kind == "error":
        return seq([(0, 392, 0.14), (0.1, 311.1, 0.2)])
    if kind == "alarm":
        notes = []
        for k in range(3):
            notes += [(k * 0.5, 1046.5, 0.15), (k * 0.5 + 0.16, 1318.5, 0.15), (k * 0.5 + 0.32, 1568, 0.18)]
        return seq(notes)
    return np.zeros(10, np.float32)
