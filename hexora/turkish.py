"""Small Turkish helpers: lower-casing done right, letters without accents, numbers in words, times."""

from __future__ import annotations

import datetime as dt
import re

_LOWER = str.maketrans({"I": "ı", "İ": "i"})
_FOLD = str.maketrans({"ı": "i", "ğ": "g", "ü": "u", "ş": "s", "ö": "o", "ç": "c", "â": "a", "î": "i", "û": "u"})


def lower(s: str) -> str:
    return s.translate(_LOWER).lower()


def fold(s: str) -> str:
    """Lower-case, no accents, no punctuation except ' : . , and digits: 'Spotify'ı Aç!' -> "spotify'i ac"."""
    s = lower(s).translate(_FOLD)
    s = s.replace("’", "'").replace("`", "'")
    s = re.sub(r"[^\w\s':.,%+\-*/]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


ONES = {"sifir": 0, "bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9}
TENS = {"on": 10, "yirmi": 20, "otuz": 30, "kirk": 40, "elli": 50, "altmis": 60, "yetmis": 70, "seksen": 80,
        "doksan": 90}
HALF = {"bucuk": 0.5, "yarim": 0.5}
NUMWORD = set(ONES) | set(TENS) | {"yuz", "bin", "milyon"}


def _parse_number(words: list[str]) -> float | None:
    total, cur = 0, 0
    if not words:
        return None
    for w in words:
        if w in ONES:
            cur += ONES[w]
        elif w in TENS:
            cur += TENS[w]
        elif w == "yuz":
            cur = (cur or 1) * 100
        elif w == "bin":
            total += (cur or 1) * 1000
            cur = 0
        elif w == "milyon":
            total += (cur or 1) * 1_000_000
            cur = 0
        else:
            return None
    return total + cur


SUFFIXES = ("'", "da", "de", "ta", "te", "a", "e", "ya", "ye", "i", "u", "yi", "yu", "si", "su", "luk", "lik",
            "dan", "den", "ten", "tan", "nci", "inci", "uncu", "unci", "ncu", "dir", "tir", "dur", "lu", "li", "le", "la")
_NUM_RE = re.compile(r"(" + "|".join(sorted(NUMWORD, key=len, reverse=True)) + r")('?(?:" +
                     "|".join(s for s in SUFFIXES if s != "'") + r"))?")


def _split_num(tok: str) -> tuple[str, str] | None:
    m = _NUM_RE.fullmatch(tok)
    return (m.group(1), m.group(2) or "") if m else None


def words_to_digits(text: str) -> str:
    """'sesi yuzde otuz bes yap' -> 'sesi yuzde 35 yap'; 'iki bucuk saat' -> '2.5 saat'. Works on folded text."""
    toks = text.split(" ")
    out: list[str] = []
    i = 0
    while i < len(toks):
        group, suffix, j = [], "", i
        while j < len(toks):
            if toks[j].startswith("yuzde") and not group:
                break  # 'yüzde' is 'percent', not 'at a hundred'
            sp = _split_num(toks[j])
            if not sp:
                break
            group.append(sp[0])
            j += 1
            if sp[1]:
                suffix = sp[1]
                break  # a suffix ends the number: 'on besde' -> 15'de
        if not group:
            if j == i:
                pass
            out.append(toks[i])
            i += 1
            continue
        if out and out[-1] == "saat" and len(group) >= 2:
            # 'saat on bes otuz' is 15:30, not 45
            for k in range(1, len(group)):
                if group[k] in TENS or group[k] == "sifir":
                    h, mi = _parse_number(group[:k]), _parse_number(group[k:])
                    if h is not None and mi is not None and h < 24 and mi < 60:
                        out.append(f"{int(h)}:{int(mi):02d}" + (("'" + suffix.lstrip("'")) if suffix else ""))
                        i = j
                        break
            else:
                k = 0
            if i == j:
                continue
        n = _parse_number(group)
        if not suffix and j < len(toks) and toks[j] in HALF:
            n = (n or 0) + 0.5
            j += 1
        num = str(int(n)) if float(n).is_integer() else str(n)
        if suffix and not suffix.startswith("'"):
            suffix = "'" + suffix
        out.append(num + suffix)
        i = j
    return " ".join(out)


# ------------------------------------------------------------------ times
UNITS = {"saniye": 1, "sn": 1, "dakika": 60, "dk": 60, "saat": 3600, "gun": 86400, "hafta": 604800}


def duration(text: str) -> tuple[int, str] | None:
    """'10 dakika', '1.5 saat', '2 saat 15 dakika' -> (seconds, the matched text)."""
    m = re.search(r"((?:\d+(?:[.,]\d+)?\s*(?:saniye|sn|dakika|dk|saat|gun|hafta)\w*\s*)+)", text)
    if not m:
        return None
    total = 0.0
    for n, unit in re.findall(r"(\d+(?:[.,]\d+)?)\s*(saniye|sn|dakika|dk|saat|gun|hafta)", m.group(1)):
        total += float(n.replace(",", ".")) * UNITS[unit]
    if "bucuk" in text[m.end():m.end() + 7]:
        unit = re.findall(r"(saniye|dakika|saat|gun)", m.group(1))[-1]
        total += UNITS[unit] / 2
    return (int(total), m.group(1).strip()) if total > 0 else None


def clock(text: str, now: dt.datetime, small_is_pm: bool = True) -> tuple[dt.datetime, str] | None:
    """'yarın 9'da', 'saat 15:30'da', 'akşam 8'de', 'bu akşam' -> the moment, and the matched text."""
    day = now.date()
    spans = []
    if re.search(r"\byarin\b", text):
        day = day + dt.timedelta(days=1)
        spans.append("yarin")
    elif re.search(r"\bobur gun\b", text):
        day = day + dt.timedelta(days=2)
        spans.append("obur gun")
    part = None
    for word, p in (("sabah", "am"), ("ogleden sonra", "pm"), ("aksam", "pm"), ("gece", "night"), ("oglen", "noon")):
        if re.search(r"\b" + word + r"\b", text):
            part = p
            spans.append(word)
            break
    m = re.search(r"(?:saat\s*)?\b(\d{1,2})(?:[:.](\d{2}))?\s*'?(?:da|de|ta|te|a|e|ya|ye)?\b", text)
    if m and ("saat" in m.group(0) or "'" in text[m.start():m.end() + 1] or spans or m.group(2)):
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        if h > 23 or mi > 59:
            return None
        if part == "pm" and h < 12:
            h += 12
        if part == "night" and 6 <= h < 12:
            h += 12
        if part is None and small_is_pm and 1 <= h <= 7 and not m.group(2):
            h += 12  # 'yarın üçte' is 15:00; nobody books the dentist at 3 a.m.
        if part is None and not spans and h < 12 and dt.datetime.combine(day, dt.time(h, mi)) <= now:
            if h + 12 < 24 and dt.datetime.combine(day, dt.time(h + 12, mi)) > now:
                h += 12  # 'saat 3'te' said at 11:00 means 15:00
        when = dt.datetime.combine(day, dt.time(h, mi))
        if when <= now and "yarin" not in spans:
            when += dt.timedelta(days=1)
        spans.append(m.group(0).strip())
        return when, " ".join(spans)
    if part and spans:
        h = {"am": 9, "pm": 19, "night": 22, "noon": 12}[part]
        when = dt.datetime.combine(day, dt.time(h, 0))
        if when <= now:
            when += dt.timedelta(days=1)
        return when, " ".join(spans)
    return None


def say_time(t: dt.datetime, now: dt.datetime) -> str:
    hm = t.strftime("%H:%M")
    if t.date() == now.date():
        return f"bugün {hm}"
    if t.date() == now.date() + dt.timedelta(days=1):
        return f"yarın {hm}"
    return t.strftime("%d.%m %H:%M")


def say_duration(sec: int) -> str:
    parts = []
    for unit, n in (("saat", 3600), ("dakika", 60), ("saniye", 1)):
        if sec >= n:
            k, sec = divmod(sec, n)
            parts.append(f"{k} {unit}")
    return " ".join(parts[:2]) or "0 saniye"


DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def say_date(d: dt.date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}, {DAYS[d.weekday()]}"


def strip_case(word: str) -> str:
    """'spotify'i' -> 'spotify', 'chromeu' stays (callers try both)."""
    return re.sub(r"'\w*$", "", word)


def number_say(x: float) -> str:
    if float(x).is_integer():
        return f"{int(x):,}".replace(",", ".")
    s = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s.rstrip("0").rstrip(",")
