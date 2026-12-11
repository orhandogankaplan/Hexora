"""Reading documents, and asking questions about the ones in your folders.

extract_text() reads txt/md/csv/json/html, Word (.docx), Excel (.xlsx), PowerPoint (.pptx) with the
standard library alone, and PDF when pypdf is installed. DocIndex keeps a small word index of the
folders you choose (in Hexora's settings folder) and finds the passages that best match a question;
the AI then answers from those passages and says which file it used.
"""

from __future__ import annotations

import html
import json
import math
import os
import re
import threading
import time
import zipfile
from collections import Counter

from . import turkish as tr

TEXT_EXT = (".txt", ".md", ".csv", ".json", ".log", ".html", ".htm", ".xml", ".ini", ".srt")
DOC_EXT = TEXT_EXT + (".docx", ".xlsx", ".pptx", ".pdf", ".odt")
MAX_BYTES = 25 * 1024 * 1024
STOP = set("""ve veya ile bir bu su o da de ki mi mu icin gibi kadar ama fakat daha cok en ne neden nasil nerede
hangi olan olarak ise ya yani hem bile sonra once kendi her tum bazi ayni diye the a an of to in and or is are
for on with by at as be""".split())


def _xml_text(data: bytes) -> str:
    t = data.decode("utf-8", "ignore")
    t = re.sub(r"</w:p>|</a:p>|<w:br/>|</row>|<text:p[^>]*/>|</text:p>", "\n", t)
    t = re.sub(r"<w:tab/>", "\t", t)
    t = re.sub(r"<[^>]+>", "", t)
    return html.unescape(t)


def extract_text(path: str, limit: int = 400_000) -> str:
    low = path.lower()
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return ""
        if low.endswith(TEXT_EXT):
            with open(path, "rb") as f:
                raw = f.read(limit * 2)
            for enc in ("utf-8", "utf-16", "cp1254", "latin-1"):
                try:
                    text = raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            if low.endswith((".html", ".htm", ".xml")):
                text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", text)))
            return text[:limit]
        if low.endswith((".docx", ".pptx", ".xlsx", ".odt")):
            with zipfile.ZipFile(path) as z:
                names = z.namelist()
                if low.endswith(".docx"):
                    parts = ["word/document.xml"]
                elif low.endswith(".odt"):
                    parts = ["content.xml"]
                elif low.endswith(".pptx"):
                    parts = sorted((n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                                   key=lambda n: int(re.findall(r"\d+", n)[-1]))
                else:  # xlsx: shared strings hold most of the words; numbers come from the sheets
                    parts = ["xl/sharedStrings.xml"] + [n for n in names if re.match(r"xl/worksheets/sheet\d+\.xml$", n)]
                out = []
                for p in parts:
                    if p in names:
                        data = z.read(p)
                        if "worksheets" in p:
                            out.append(" ".join(re.findall(r"<v>([^<]{1,40})</v>", data.decode("utf-8", "ignore"))))
                        else:
                            out.append(_xml_text(data))
                return "\n".join(out)[:limit]
        if low.endswith(".pdf"):
            try:
                from pypdf import PdfReader
            except ImportError:
                return ""
            r = PdfReader(path)
            out, n = [], 0
            for page in r.pages[:200]:
                t = page.extract_text() or ""
                out.append(t)
                n += len(t)
                if n > limit:
                    break
            return "\n".join(out)[:limit]
    except Exception:
        return ""
    return ""


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"\w+", tr.fold(text)) if len(w) > 2 and w not in STOP]


def _stem(w: str) -> str:
    """A rough Turkish stem: the first 6 letters catch most suffixed forms ('depozitonun' ~ 'depozito')."""
    return w[:6]


class DocIndex:
    def __init__(self, path: str):
        self.path = path
        self.files: dict[str, dict] = {}     # path -> {mtime, chunks: [text], tf: [Counter as dict]}
        self.lock = threading.Lock()
        self.building = False
        self.progress = (0, 0)
        try:
            with open(path, encoding="utf-8") as f:
                self.files = json.load(f)
        except (OSError, ValueError):
            self.files = {}

    def save(self):
        tmp = self.path + ".tmp"
        with self.lock, open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.files, f, ensure_ascii=False)
        os.replace(tmp, self.path)

    @staticmethod
    def chunks(text: str, size: int = 900) -> list[str]:
        paras = [p.strip() for p in re.split(r"\n\s*\n|\n(?=\S)", text) if p.strip()]
        out, cur = [], ""
        for p in paras:
            if len(cur) + len(p) > size and cur:
                out.append(cur)
                cur = ""
            cur = (cur + "\n" + p).strip()
            while len(cur) > size * 1.6:
                out.append(cur[:size])
                cur = cur[size:]
        if cur:
            out.append(cur)
        return out

    def build(self, folders: list[str], done=lambda n: None):
        """Index new and changed files in the background; drop ones that are gone."""
        if self.building:
            return

        def work():
            self.building = True
            try:
                found = []
                for root in folders:
                    for dirpath, dirs, files in os.walk(root):
                        dirs[:] = [d for d in dirs if not d.startswith((".", "$", "node_modules", "__"))]
                        for fn in files:
                            if fn.lower().endswith(DOC_EXT) and not fn.startswith("~$"):
                                found.append(os.path.join(dirpath, fn))
                        if len(found) > 3000:
                            break
                keep = set(found)
                with self.lock:
                    for p in list(self.files):
                        if p not in keep:
                            del self.files[p]
                for i, p in enumerate(found):
                    self.progress = (i + 1, len(found))
                    try:
                        mt = os.path.getmtime(p)
                    except OSError:
                        continue
                    if p in self.files and self.files[p]["mtime"] == mt:
                        continue
                    text = extract_text(p)
                    ch = self.chunks(text) if text.strip() else []
                    entry = {"mtime": mt, "chunks": ch,
                             "tf": [dict(Counter(_stem(w) for w in words(c + " " + os.path.basename(p)))) for c in ch]}
                    with self.lock:
                        self.files[p] = entry
                self.save()
            finally:
                self.building = False
                done(len(self.files))
        threading.Thread(target=work, daemon=True, name="hexora-docs").start()

    def search(self, question: str, k: int = 4) -> list[tuple[str, str, float]]:
        """The k passages that best match the question: (file path, passage, score)."""
        q = [_stem(w) for w in words(question)]
        if not q:
            return []
        with self.lock:
            items = [(p, c, tf) for p, e in self.files.items() for c, tf in zip(e["chunks"], e["tf"])]
        if not items:
            return []
        n = len(items)
        df = Counter()
        for _p, _c, tf in items:
            for w in set(q):
                if w in tf:
                    df[w] += 1
        avg = sum(sum(tf.values()) for _p, _c, tf in items) / n or 1
        scored = []
        for p, c, tf in items:
            length = sum(tf.values()) or 1
            s = 0.0
            for w in q:
                f = tf.get(w, 0)
                if not f:
                    continue
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * length / avg))
            if s > 0:
                scored.append((p, c, s))
        scored.sort(key=lambda x: -x[2])
        return scored[:k]

    def stats(self) -> tuple[int, int]:
        with self.lock:
            return len(self.files), sum(len(e["chunks"]) for e in self.files.values())
