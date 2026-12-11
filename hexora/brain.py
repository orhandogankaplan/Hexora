"""Understanding Turkish commands, without any AI service.

A sentence is cleaned up (lower-case, no accents, numbers as digits), then checked against a
list of skills, most specific first. Each skill pulls what it needs out of the sentence
(an app name, a number, a time) and answers in one short, natural sentence.

Everything that touches the PC goes through `dev` (see device.py), so this file runs and is
tested anywhere.
"""

from __future__ import annotations

import datetime as dt
import difflib
import json
import math
import re
import threading
import time
import urllib.parse
import urllib.request

from . import turkish as tr

from .reply import OK, Reply, pick  # noqa: F401  (re-exported for older imports)
from .more import MoreSkills


# ------------------------------------------------------------------ app names as people say them
ALIASES = {
    # what speech recognition writes for brand names -> what to look for
    "krom": "chrome", "kirom": "chrome", "google chrome": "chrome", "gugil krom": "chrome", "crome": "chrome",
    "spotifay": "spotify", "spotfy": "spotify", "ispotify": "spotify", "spotify": "spotify",
    "diskord": "discord", "dizkord": "discord", "discord": "discord",
    "vatsap": "whatsapp", "vatsapp": "whatsapp", "whatsap": "whatsapp", "wotsap": "whatsapp", "watsap": "whatsapp",
    "yutup": "youtube", "yu tup": "youtube", "youtub": "youtube",
    "telegram": "telegram", "stim": "steam", "steam": "steam", "epik": "epic games", "obs": "obs",
    "vs kod": "visual studio code", "vi es kod": "visual studio code", "vscode": "visual studio code",
    "kod": "visual studio code", "visual studio code": "visual studio code",
    "edc": "edge", "ec": "edge", "microsoft edge": "edge", "edge": "edge", "fayerfoks": "firefox", "firefox": "firefox",
    "opera": "opera", "brave": "brave", "netflix": "netflix", "instagram": "instagram", "tiktok": "tiktok",
    "word": "word", "vord": "word", "ekzel": "excel", "eksel": "excel", "excel": "excel", "pavir poynt": "powerpoint",
    "powerpoint": "powerpoint", "outlook": "outlook", "zum": "zoom", "zoom": "zoom", "teams": "teams", "tims": "teams",
    "not defteri": "notepad", "notepad": "notepad", "hesap makinesi": "calculator", "hesap makinasi": "calculator",
    "paint": "paint", "peynt": "paint", "dosya gezgini": "explorer", "dosyalar": "explorer", "bilgisayarim": "explorer",
    "gorev yoneticisi": "task manager", "ayarlar": "settings", "denetim masasi": "control panel",
    "komut istemi": "cmd", "terminal": "terminal", "kamera": "camera", "takvim": "calendar", "posta": "mail",
    "ekran alintisi": "snipping tool", "github desktop": "github desktop", "github": "github desktop",
}
BUILTIN_APPS = {   # things every Windows PC has, opened without the Start menu list
    "notepad": "notepad.exe", "calculator": "calc.exe", "paint": "mspaint.exe", "explorer": "explorer.exe",
    "task manager": "taskmgr.exe", "settings": "ms-settings:", "control panel": "control.exe", "cmd": "cmd.exe",
    "terminal": "wt.exe", "camera": "microsoft.windows.camera:", "snipping tool": "ms-screenclip:",
}
SITES = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com", "instagram": "https://www.instagram.com",
    "twitter": "https://x.com", "x": "https://x.com", "netflix": "https://www.netflix.com",
    "gmail": "https://mail.google.com", "github": "https://github.com", "chatgpt": "https://chatgpt.com",
    "claude": "https://claude.ai", "wikipedia": "https://tr.wikipedia.org", "haritalar": "https://maps.google.com",
    "harita": "https://maps.google.com", "tiktok": "https://www.tiktok.com", "trendyol": "https://www.trendyol.com",
    "hepsiburada": "https://www.hepsiburada.com", "amazon": "https://www.amazon.com.tr", "eksi": "https://eksisozluk.com",
    "eksi sozluk": "https://eksisozluk.com", "linkedin": "https://www.linkedin.com", "twitch": "https://www.twitch.tv",
}
CASE_ENDS = ("'yi", "'yu", "'yı", "'ni", "'nu", "'i", "'u", "'a", "'e", "'ya", "'ye", "'da", "'de", "'ta", "'te",
             "yi", "yu", "ni", "nu", "i", "u", "a", "e", "ya", "ye", "da", "de", "ta", "te")
FILLER = {"bana", "bir", "lutfen", "hemen", "simdi", "bi", "su", "sunu", "biraz", "acaba", "bilgisayarda",
          "bilgisayarin", "pc", "de", "da", "hadi", "hexora", "hey", "ya", "abi", "kanka", "mi", "mu"}


def candidates(name: str) -> list[str]:
    """'spotify'i' / 'spotifyi' / 'chromeu' -> ['spotify', ...]: the name with case endings tried off."""
    name = name.strip(" '")
    out = [name]
    base = re.sub(r"'\w*$", "", name)
    if base != name:
        out.append(base)
    for end in CASE_ENDS:
        e = end.lstrip("'")
        if base.endswith(e) and len(base) - len(e) >= 2:
            out.append(base[: -len(e)])
    return list(dict.fromkeys(out))


def resolve_app(name: str, installed: list[str]) -> str | None:
    """Best installed app (or alias) for a spoken name. installed: app names, folded."""
    for cand in candidates(name):
        target = ALIASES.get(cand, cand)
        if target in BUILTIN_APPS:
            return target
        for a in installed:
            if a == target:
                return a
        for a in installed:
            if a.startswith(target + " ") or a.startswith(target):
                return a
        for a in installed:
            if re.search(r"\b" + re.escape(target) + r"\b", a):
                return a
    best = difflib.get_close_matches(candidates(name)[-1], installed + list(ALIASES), n=1, cutoff=0.78)
    if best:
        b = best[0]
        return ALIASES.get(b, b) if b in ALIASES and ALIASES[b] not in installed else b
    return None


# ------------------------------------------------------------------ the brain
_LOOSE = {"i": "[iıİI]", "s": "[sşSŞ]", "g": "[gğGĞ]", "u": "[uüUÜ]", "o": "[oöOÖ]", "c": "[cçCÇ]", " ": r"\s+"}


class Brain(MoreSkills):
    def __init__(self, dev, store: dict, now=dt.datetime.now):
        self.dev = dev              # device.Device: does things on the PC
        self.store = store          # persisted: reminders, notes, custom commands, city, name
        self.now = now
        self.lock = threading.RLock()
        self.last: Reply | None = None
        m = {fn.__name__: (fn, p) for fn, p in self.more_skills()}
        self.skills = [
            (self.custom, None),
            m["briefing"],
            m["translate"],
            (self.greet, r"^(merhaba|selam|selamlar|hey|gunaydin|iyi aksamlar|iyi geceler|naber|nasilsin|ne haber)\b"),
            (self.thanks, r"\b(tesekkur|sagol|sag ol|eyvallah|mersi)\w*"),
            (self.who, r"\b(adin ne|sen kimsin|kimsin sen|ismin ne)\b"),
            (self.help, r"\b(neler yapabilirsin|ne yapabilirsin|yardim|komutlar|neler biliyorsun)\b"),
            (self.joke, r"\b(fikra|saka yap|guldur|espri)\b"),
            (self.cancel_shutdown, r"\b(kapatmayi|kapanmayi|zamanlayiciyi|alarmi|hatirlatmayi|hatirlaticiyi) iptal\b|\biptal et\b"),
            (self.type_text, r"^(yaz|dikte|sunu yaz)\b"),
            (self.ai_clipboard, r"\b(pano\w*|kopyaladigim\w*)\b.*\b(ozetle|duzelt|cevap yaz|cevapla)\b"),
            m["messages"],
            m["docs_ai"],
            m["screen_ai"],
            m["file_ai"],
            (self.note, r"\bnot (al|et|ekle)\b|\bnotlarimi\b|\bnotlari (oku|goster|sil)\b"),
            m["routine"],
            m["calendar"],
            (self.reminder, r"\bhatirlat\w*\b|\bhatirlatici\w*\b|\buyandir\b|\balarm\b"),
            (self.timer, r"\b(zamanlayici|sayac|geri sayim)\b|\b\d+(?:[.,]\d+)? ?(saniye|dakika|saat)\w* (kur|say|ayarla)\b"),
            m["units"],
            m["sysinfo"],
            m["toggles"],
            m["home"],
            (self.power, r"\b(kilitle|uyut|uyku|yeniden baslat|bilgisayari kapat|kendini kapat|bilgisayar(?:i)? \S* ?kapan)\b|\bsonra kapat\b|\bkapat(?:ilsin)? \d"),
            m["screen_peek"],
            (self.screenshot, r"\bekran (goruntusu|resmi|fotografi)\b|\bss al\b"),
            (self.desktop, r"\bmasaustu\w*\b(?! ?\w* ?(dosya|klasor|deki|ndeki))|\b(tum )?pencereleri (kucult|gizle)\b"),
            m["news"],
            m["scores"],
            (self.search, r"^(youtube|google|spotify|wikipedia|vikipedi|trendyol|amazon|haritalar|harita)\w*'?(da|de|ta|te)\b|\b(ara|arastir)\b|\bbul\b$"),
            m["windows"],
            m["files"],
            m["play_music"],
            (self.media, r"\b(sarki|muzi[kg]|parca|video)\w*\b|\b(durdur|devam et|oynat|sonraki|onceki|gec)\b"),
            (self.volume, r"\bses\w*\b|\bsustur\b|\bsessize al\b"),
            (self.brightness, r"\bparlakli[kg]\w*\b|\bekran\w* (karart|aydinlat)"),
            (self.clock, r"\bsaat kac\b|\bsaat ne\b|\bkac saat\b(?! sonra)|\bgunlerden ne\b|\bbugun (ne|hangi gun)|\btarih\b|\bayin kaci\b"),
            (self.weather, r"\bhava\w*\b|\byagmur\b|\bsicaklik\b|\bkac derece\b"),
            (self.currency, r"\b(dolar|euro|avro|sterlin|pound|frank|yen|ruble|tl|lira)\b.*\b(kac|ne kadar|kur|eder)\b|\bkac (dolar|euro|tl|lira)\b|\bkur\w*\b"),
            (self.calc, r"\d\s*(arti|eksi|carpi|bolu|x|\*|/|\+|-)\s*\d|\byuzde \d+\b.*\b(kac|nedir|eder)\b|\b\d+'?\w* yuzde\b|\bkarekok\w*\b|\bkaresi\b"),
            (self.open_site, r"\b(sitesi\w*|sayfa\w*)\b.*\bac\b"),
            (self.close_app, r"\bkapat\b"),
            (self.open_app, r"\b(ac|baslat|calistir|acar misin|acsana|ac bakalim)\b"),
            (self.clipboard, r"\bpano\w*\b|\bkopyaladigim\w*\b"),
            (self.wiki, r"\b(kimdir|nedir|kim|ne demek|nerede|nerededir|hakkinda)\b"),
        ]
        self.last_skill = None
        self.last_f = ""

    # ---------------------------------------------------------------- entry
    def ask(self, text: str, _depth: int = 0) -> Reply:
        raw = self.apply_fixes(text.strip())
        raw = re.sub(r"(?i)^\s*(hey|hay|ey)?\s*hexora\b[\s,]*", "", raw).strip() or raw
        if not raw:
            return Reply("", ok=False, kind="unknown")
        f = tr.words_to_digits(tr.fold(raw))
        with self.lock:
            skill, r = self._run(f, raw)
            # 'Spotify'ı aç ve sesi 30 yap': several commands in one sentence
            if _depth == 0 and (r is None or skill in ("open_app", "close_app", "volume", "media", "open_site",
                                                       "brightness", "toggles", "desktop", "windows")):
                parts = [p.strip(" ,") for p in re.split(r"\s*(?:,| ve | sonra | ardindan | ayrica | bir de )\s*", f) if p.strip(" ,")]
                if len(parts) > 1 and all(self._which(p) for p in parts):
                    raw_parts = self._split_raw(raw, len(parts))
                    replies = [self.ask(rp, _depth=1) for rp in raw_parts]
                    self._count("chain")
                    return Reply(" ".join(x.text for x in replies), ok=all(x.ok for x in replies), kind="done")
            if r is None:
                r = self._follow_on(f, raw)
            if r is None and _depth == 0:
                r = self.chat_ai(raw)
            if r is None:
                r = Reply(pick(self.unknown_words()), ok=False, kind="unknown")
            self.last = r
            return r

    def _run(self, f: str, raw: str):
        for skill, pattern in self.skills:
            if pattern is None or re.search(pattern, f):
                try:
                    r = skill(f, raw)
                except Exception as e:  # a skill should never take the whole assistant down
                    r = Reply(f"Bunu yaparken bir sorun çıktı: {e}", ok=False, kind="error")
                if r is not None:
                    name = skill.__name__
                    if r.ok and name != "custom":
                        self.last_skill, self.last_f = name, f
                    self._count(name)
                    return name, r
        return None, None

    def _which(self, f: str) -> str | None:
        """Which skill would take this sentence (without doing anything)."""
        for skill, pattern in self.skills:
            if pattern is not None and re.search(pattern, f) and skill.__name__ not in ("wiki", "search", "greet"):
                return skill.__name__
        return None

    @staticmethod
    def _split_raw(raw: str, n: int) -> list[str]:
        parts = [p.strip(" ,") for p in re.split(r"\s*(?:,|\bve\b|\bsonra\b|\bardından\b|\bayrıca\b|\bbir de\b)\s*", raw, flags=re.I)
                 if p.strip(" ,")]
        return parts if len(parts) == n else [raw]

    def _follow_on(self, f: str, raw: str):
        """'biraz daha', 'bir daha', 'tekrar': carry on with what was just done."""
        if not self.last_skill or not re.search(r"\b(daha|tekrar|bir daha|yine|ayni|biraz)\b", f):
            return None
        prev = self.last_f
        if self.last_skill in ("volume", "brightness"):
            down = re.search(r"\b(kis|azalt|dusur|asagi|karart)\b", f) or (
                not re.search(r"\b(ac|artt?ir|yukselt|yukari)\b", f) and re.search(r"\b(kis|azalt|dusur|karart)\b", prev))
            noun = "sesi" if self.last_skill == "volume" else "parlakligi"
            return getattr(self, self.last_skill)(f"{noun} biraz {'kis' if down else 'ac'}", raw)
        if self.last_skill in ("media", "joke", "news", "weather", "currency", "clock"):
            return dict(self.skills_by_name())[self.last_skill](prev, raw)
        return None

    def skills_by_name(self):
        return [(fn.__name__, fn) for fn, _p in self.skills]

    # ---------------------------------------------------------------- persona, fixes, stats
    def persona(self) -> str:
        return self.store.get("persona", "normal")

    def ok_words(self):
        return {"ciddi": ["Tamam.", "Yapıldı.", "Anlaşıldı."],
                "kanka": ["Hallettim kanka.", "Tamamdır.", "Oldu bil.", "Bitti bile."]}.get(self.persona(), OK)

    def unknown_words(self):
        return {"ciddi": ["Anlayamadım. Tekrar eder misiniz?", "Bu komutu tanımıyorum."],
                "kanka": ["Kanka bunu çakamadım, bir daha der misin?", "Kanka bunu bilmiyorum. 'Neler yapabilirsin' de."]
                }.get(self.persona(), ["Bunu anlayamadım. Tekrar söyler misin?", "Tam anlayamadım, bir daha dener misin?",
                                       "Bunu henüz bilmiyorum. 'Neler yapabilirsin' diyebilirsin."])

    def apply_fixes(self, text: str) -> str:
        """Corrections you taught: 'kuzu kuzu' heard as 'kuzu muzu' and so on."""
        for fx in self.store.get("fixes", []):
            heard, meant = fx.get("heard", "").strip(), fx.get("meant", "").strip()
            if not heard or not meant:
                continue
            pat = "".join(_LOOSE.get(ch, re.escape(ch)) for ch in tr.fold(heard))
            text = re.sub(r"(?i)(?<!\w)" + pat + r"(?!\w)", meant, text)
        return text

    def _count(self, name: str):
        st = self.store.setdefault("stats", {})
        st[name] = st.get(name, 0) + 1
        day = self.now().date().isoformat()
        daily = self.store.setdefault("daily", {})
        daily[day] = daily.get(day, 0) + 1
        for k in sorted(daily)[:-60]:
            daily.pop(k, None)

    # ---------------------------------------------------------------- talk
    def greet(self, f, raw):
        name = self.store.get("user_name")
        h = self.now().hour
        if "nasilsin" in f or "naber" in f or "ne haber" in f:
            return Reply(pick({"ciddi": ["İyiyim, teşekkürler. Nasıl yardımcı olabilirim?"],
                               "kanka": ["Bomba gibiyim kanka, sen?", "Takılıyoruz işte. Ne yapalım?"]}
                              .get(self.persona(), ["İyiyim, sen nasılsın?", "Harikayım. Ne yapalım?"])))
        part = "Günaydın" if 5 <= h < 12 else "İyi akşamlar" if h >= 18 else "Merhaba"
        if "iyi geceler" in f:
            return Reply("İyi geceler" + (f" {name}" if name else "") + ". Uykun bölünmesin.")
        return Reply(f"{part}{' ' + name if name else ''}! Ne yapayım?")

    def thanks(self, f, raw):
        return Reply(pick({"ciddi": ["Rica ederim."], "kanka": ["Ne demek kanka.", "Lafı mı olur.", "Her zaman."]}
                          .get(self.persona(), ["Rica ederim.", "Ne demek.", "Her zaman."])))

    def who(self, f, raw):
        return Reply("Ben Hexora, bilgisayarının sesli asistanıyım. Program açarım, sesi ayarlarım, hatırlatırım, "
                     "hava durumunu söylerim.")

    def help(self, f, raw):
        return Reply("Mesela şunları diyebilirsin: Spotify'ı aç, sesi yüzde otuz yap, şarkıyı geç, "
                     "on dakikalık zamanlayıcı kur, yarın dokuzda toplantıyı hatırlat, hava nasıl, dolar kaç, "
                     "Atatürk kimdir, ekran görüntüsü al, bilgisayarı kilitle.", kind="info")

    JOKES = [
        "Bilgisayarım neden üşüdü biliyor musun? Windows'u açık bırakmışım.",
        "Programcı markete gitmiş. Eşi demiş ki: bir ekmek al, yumurta varsa altı tane al. Altı ekmekle dönmüş.",
        "Klavyem bana küsmüş. Çok fazla Escape'e basıyormuşum.",
        "Bir bayt diğerine sormuş: iyi misin? Hayır, demiş, biraz bit'kinim.",
        "Wi-Fi şifremi değiştirdim: 'yanlış şifre'. Artık herkes yanlış girince şifreyi söylüyor.",
        "Temel bilgisayar almış. Fare kablosuz diye peynir koymamış, bekliyormuş gelsin diye.",
        "Neden yazılımcılar gözlük takar? Çünkü C göremezler.",
    ]

    def joke(self, f, raw):
        return Reply(pick(self.JOKES))

    # ---------------------------------------------------------------- custom commands
    def custom(self, f, raw):
        for c in self.store.get("custom", []):
            phrase = tr.fold(c.get("say", ""))
            if phrase and (f == phrase or f.rstrip(" .!") == phrase):
                done = []
                for step in c.get("do", []):
                    r = self.ask(step) if not step.startswith(("http://", "https://")) else self._open_url(step)
                    done.append(r.ok)
                answer = c.get("answer") or pick(self.ok_words())
                return Reply(answer, ok=all(done) if done else True, kind="done")
        return None

    # ---------------------------------------------------------------- apps
    def open_app(self, f, raw):
        m = re.search(r"^(.*?)\s*\b(ac|baslat|calistir|acar misin|acsana|ac bakalim)\b", f)
        name = self._clean_name(m.group(1) if m else "")
        if not name:
            return Reply("Neyi açayım?", ok=False)
        key = next((cnd for cnd in candidates(name) if cnd in SITES), None)
        if key and (key in ("youtube", "google", "gmail", "instagram", "twitter", "x", "netflix", "tiktok")
                    or resolve_app(name, self.dev.app_names()) is None):
            label = {"youtube": "YouTube", "tiktok": "TikTok", "x": "X"}.get(key, key.capitalize())
            return self._open_url(SITES[key], f"{label} açılıyor.")
        app = resolve_app(name, self.dev.app_names())
        if app is None:
            for cand in candidates(name):
                if cand in SITES:
                    return self._open_url(SITES[cand], f"{cand.capitalize()} açılıyor.")
            return Reply(f"'{name}' diye bir program bulamadım.", ok=False, kind="error")
        ok = self.dev.open_app(app)
        pretty = self.dev.app_title(app)
        return Reply(f"{pretty} açılıyor." if ok else f"{pretty} açılamadı.", ok=ok, kind="done")

    def close_app(self, f, raw):
        if re.search(r"\b(sesi|muzigi|ekrani)\b", f):
            return None
        m = re.search(r"^(.*?)\s*\bkapat\b", f)
        name = self._clean_name(m.group(1) if m else "")
        if not name or name in ("bilgisayari", "pc", "bilgisayar"):
            return None
        if name in ("pencereyi", "bu pencereyi", "bunu", "pencere"):
            ok = self.dev.close_window()
            return Reply(pick(self.ok_words()) if ok else "Pencereyi kapatamadım.", ok=ok, kind="done")
        app = resolve_app(name, self.dev.app_names()) or candidates(name)[-1]
        n = self.dev.close_app(app)
        if n:
            return Reply(f"{self.dev.app_title(app)} kapatıldı.", kind="done")
        return Reply(f"Açık bir {self.dev.app_title(app)} bulamadım.", ok=False, kind="error")

    def _clean_name(self, s: str) -> str:
        words = [w for w in s.split() if w not in FILLER]
        return " ".join(words).strip(" ,.")

    def open_site(self, f, raw):
        m = re.search(r"^(.*?)\s*\b(sitesi\w*|sayfa\w*)\b", f)
        name = self._clean_name(m.group(1) if m else "")
        for cand in candidates(name):
            if cand in SITES:
                label = self._restore_words(cand, raw)
                return self._open_url(SITES[cand], f"{label[:1].upper() + label[1:]} açılıyor.")
            if re.fullmatch(r"[\w-]+(\.[\w-]+)+", cand):
                return self._open_url("https://" + cand, f"{cand} açılıyor.")
        q = urllib.parse.quote(name)
        return self._open_url(f"https://www.google.com/search?q={q}&btnI=1", f"{name} açılıyor.")

    def _open_url(self, url, say=None):
        ok = self.dev.open_url(url)
        return Reply(say or pick(self.ok_words()), ok=ok, kind="done")

    def search(self, f, raw):
        m = re.search(r"^(youtube|google|spotify|wikipedia|vikipedi|trendyol|amazon|haritalar|harita)\w*'?(?:da|de|ta|te)? (.+?) (ara|arastir|bul|ac|cal|oynat)\b", f)
        if m:
            where, q = m.group(1), m.group(2)
        else:
            m = re.search(r"^(.+?) (ara|arastir|bul)\b", f)
            if not m:
                return None
            where, q = "google", m.group(1)
            q = re.sub(r"\b(google'?(da|de)?|internette)\b", "", q).strip()
        q = self._clean_name(q)
        if not q:
            return Reply("Neyi arayayım?", ok=False)
        enc = urllib.parse.quote(q)
        urls = {"youtube": f"https://www.youtube.com/results?search_query={enc}",
                "spotify": f"https://open.spotify.com/search/{enc}",
                "wikipedia": f"https://tr.wikipedia.org/w/index.php?search={enc}",
                "vikipedi": f"https://tr.wikipedia.org/w/index.php?search={enc}",
                "trendyol": f"https://www.trendyol.com/sr?q={enc}", "amazon": f"https://www.amazon.com.tr/s?k={enc}",
                "haritalar": f"https://www.google.com/maps/search/{enc}", "harita": f"https://www.google.com/maps/search/{enc}"}
        url = urls.get(where, f"https://www.google.com/search?q={enc}")
        label = {"youtube": "YouTube'da", "spotify": "Spotify'da", "haritalar": "Haritada", "harita": "Haritada"}.get(where, "")
        return self._open_url(url, f"{label + ' ' if label else ''}{q} için arıyorum.")

    # ---------------------------------------------------------------- sound & screen
    def volume(self, f, raw):
        if re.search(r"\b(sesi|sesini)?\s*(kapat|sustur|sessize al)\b|\bsustur\b", f) and not re.search(r"\d", f):
            self.dev.mute(True)
            return Reply("Ses kapatıldı.", kind="done")
        if re.search(r"\bsesi (geri )?ac\b(?! \d)", f) and not re.search(r"\d|biraz|daha|cok", f):
            self.dev.mute(False)
            return Reply("Ses açıldı.", kind="done")
        m = re.search(r"(\d+)", f)
        if m:
            v = max(0, min(100, int(m.group(1))))
            self.dev.set_volume(v)
            return Reply(f"Ses yüzde {v}.", kind="done")
        up = re.search(r"\b(ac|artt?ir|yukselt|yukari|daha yuksek|kok|ver)\b", f)
        down = re.search(r"\b(kis|azalt|dusur|asagi|alcalt)\b", f)
        if up or down:
            step = 20 if re.search(r"\bcok\b", f) else 10
            v = self.dev.change_volume(step if up and not down else -step)
            return Reply(f"Ses yüzde {v}.", kind="done")
        if re.search(r"\bses\w* (kac|ne kadar|seviye)", f):
            return Reply(f"Ses yüzde {self.dev.get_volume()}.")
        return None

    def brightness(self, f, raw):
        m = re.search(r"(\d+)", f)
        if m:
            v = max(0, min(100, int(m.group(1))))
        elif re.search(r"\b(artir|yukselt|ac|aydinlat)\b", f):
            v = min(100, self.dev.get_brightness() + 20)
        elif re.search(r"\b(azalt|dusur|kis|karart)\b", f):
            v = max(0, self.dev.get_brightness() - 20)
        else:
            return Reply(f"Parlaklık yüzde {self.dev.get_brightness()}.")
        ok = self.dev.set_brightness(v)
        return Reply(f"Parlaklık yüzde {v}." if ok else "Bu ekranın parlaklığını değiştiremiyorum.", ok=ok, kind="done")

    def media(self, f, raw):
        if re.search(r"\b(bu )?(sarki|parca)\w* (ne|kim)|\bne caliyor\b|\bkimin sarkisi\b", f):
            np = self.dev.now_playing()
            return Reply(np if np else "Şu an çalan bir şey göremiyorum.")
        if re.search(r"\b(sonraki|gec|atla|degistir|siradaki)\b", f) and not re.search(r"\b(onceki|geri)\b", f):
            self.dev.media("next")
            return Reply("Sonraki şarkı.", kind="done")
        if re.search(r"\b(onceki|geri al|basa)\b", f):
            self.dev.media("prev")
            return Reply("Önceki şarkı.", kind="done")
        if re.search(r"\b(durdur|duraklat|kapat|sustur|beklet)\b", f):
            self.dev.media("pause")
            return Reply("Durdurdum.", kind="done")
        if re.search(r"\b(devam|oynat|cal|baslat|ac)\b", f):
            if re.search(r"\b(sarki|muzi[kg])\w* (ac|cal)\b", f) and not re.search(r"\b(devam|oynat)\b", f):
                if self.dev.now_playing() == "":
                    ok = self.dev.open_app(resolve_app("spotify", self.dev.app_names()) or "spotify")
                    if ok:
                        return Reply("Spotify açılıyor.", kind="done")
            self.dev.media("play")
            return Reply("Çalıyor.", kind="done")
        return None

    def screenshot(self, f, raw):
        path = self.dev.screenshot()
        if path:
            return Reply("Ekran görüntüsü alındı, Resimler klasörüne kaydettim.", kind="done", data={"path": path})
        return Reply("Ekran görüntüsü alamadım.", ok=False, kind="error")

    def desktop(self, f, raw):
        self.dev.show_desktop()
        return Reply(pick(self.ok_words()), kind="done")

    def power(self, f, raw):
        if re.search(r"\bkilitle\b", f):
            self.dev.lock()
            return Reply("Kilitliyorum.", kind="done")
        if re.search(r"\b(uyut|uyku)\b", f):
            self.dev.sleep()
            return Reply("İyi uykular.", kind="done")
        d = tr.duration(f)
        restart = bool(re.search(r"\byeniden baslat\b", f))
        if d:
            self.dev.shutdown_in(d[0], restart)
            what = "yeniden başlayacak" if restart else "kapanacak"
            return Reply(f"Bilgisayar {tr.say_duration(d[0])} sonra {what}. İptal etmek için 'kapatmayı iptal et' de.",
                         kind="done")
        if re.search(r"\b(bilgisayari kapat|kendini kapat|yeniden baslat)\b", f):
            # never power off on one sentence: give a minute to change your mind
            self.dev.shutdown_in(60, restart)
            return Reply(("Bir dakika içinde yeniden başlıyor." if restart else "Bilgisayar bir dakika içinde kapanacak.")
                         + " Vazgeçersen 'iptal et' de.", kind="done")
        return None

    def cancel_shutdown(self, f, raw):
        if re.search(r"\b(zamanlayici|alarm|hatirlat)\w*", f):
            n = self.cancel_timers(all_=True)
            return Reply(f"{n} zamanlayıcı iptal edildi." if n else "Kurulu bir zamanlayıcı yok.")
        self.dev.cancel_shutdown()
        n = self.cancel_timers(all_=False)
        return Reply("İptal ettim." + (" Zamanlayıcı da durdu." if n else ""), kind="done")

    def clipboard(self, f, raw):
        text = self.dev.clipboard_text()
        if not text:
            return Reply("Panoda yazı yok.", ok=False)
        if re.search(r"\b(kac|uzunluk|kelime)\b", f):
            return Reply(f"Panoda {len(text.split())} kelime var.")
        return Reply(text[:400])

    def type_text(self, f, raw):
        m = re.match(r"^\s*(?:hey\s+)?(?:hexora[\s,]+)?(?:yaz|dikte et|dikte|şunu yaz|sunu yaz)\s*[:,]?\s*(.+)$", raw, re.I | re.S)
        text = m.group(1).strip() if m else ""
        if not text:
            return Reply("Ne yazayım?", ok=False)
        self.dev.type_text(text)
        return Reply("Yazdım.", kind="done", data={"quiet": True})

    # ---------------------------------------------------------------- time
    def clock(self, f, raw):
        now = self.now()
        if re.search(r"\bsaat\b", f) and not re.search(r"\b(tarih|gun|ayin)\b", f):
            return Reply(f"Saat {now.strftime('%H:%M')}.")
        return Reply(f"Bugün {tr.say_date(now.date())}.")

    def timer(self, f, raw):
        d = tr.duration(f)
        if not d:
            if re.search(r"\b(kac|ne kadar|kaldi)\b", f):
                return self._timers_left()
            return Reply("Kaç dakikalık zamanlayıcı kurayım?", ok=False)
        label = "Zamanlayıcı"
        self.add_timer(self.now() + dt.timedelta(seconds=d[0]), label, kind="timer")
        return Reply(f"{tr.say_duration(d[0])} sayıyorum.", kind="done")

    def reminder(self, f, raw):
        if re.search(r"\b(hatirlatici|hatirlatma)\w* (oku|neler|ne var|listele|soyle|goster)|\bneleri hatirlat", f):
            return self._list_reminders()
        now = self.now()
        when, span = None, ""
        d = tr.duration(f)
        if d and re.search(r"\bsonra\b", f):
            when, span = now + dt.timedelta(seconds=d[0]), d[1] + " sonra"
        else:
            c = tr.clock(f, now, small_is_pm=not re.search(r"uyandir|alarm", f))
            if c:
                when, span = c
        if when is None:
            return Reply("Ne zaman hatırlatayım? Mesela 'on dakika sonra' ya da 'yarın dokuzda'.", ok=False)
        what = f
        for piece in (span, "sonra", "bana", "beni", "lutfen", "uyandir", "alarm kur", "alarm", "saat", " diye"):
            what = what.replace(piece, " ")
        what = re.sub(r"\bhatirlat\w*\b", " ", what)
        what = re.sub(r"\b\d{1,2}([:.]\d{2})?'?\w*\b", " ", what)
        what = re.sub(r"\s+", " ", what).strip(" ,.")
        what = re.sub(r"\b(beni|bana|diye)\b", " ", what)
        what = re.sub(r"\s+", " ", what).strip(" ,.")
        what = self._restore_words(what, raw) or ("Uyanma vakti" if re.search(r"uyandir|alarm", f) else "Hatırlatma")
        self.add_timer(when, what, kind="reminder")
        return Reply(f"Tamam, {tr.say_time(when, now)}'da hatırlatacağım: {what}.", kind="done")

    def _restore_words(self, folded_part: str, raw: str) -> str:
        """Give back the user's own spelling (with Turkish letters) for a folded slice of the sentence."""
        if not folded_part:
            return ""
        words = raw.split()
        fw = [tr.fold(w) for w in words]
        target = folded_part.split()
        n = len(target)
        for i in range(len(fw) - n + 1):
            chunk = fw[i:i + n]
            if chunk[:-1] == target[:-1] and chunk[-1].startswith(target[-1]):
                out = words[i:i + n]
                last = out[-1]
                # 'Ankara'da' asked as 'ankara': give back 'Ankara' (folding keeps letters one-to-one)
                out[-1] = last[:len(target[-1])] if len(chunk[-1]) > len(target[-1]) else last
                return " ".join(out).strip(" ,.")
        return folded_part

    def _list_reminders(self):
        items = sorted(self.store.get("timers", []), key=lambda t: t["at"])
        if not items:
            return Reply("Kurulu hatırlatıcın yok.")
        now = self.now()
        parts = [f"{tr.say_time(dt.datetime.fromtimestamp(t['at']), now)}: {t['label']}" for t in items[:5]]
        return Reply(f"{len(items)} hatırlatıcın var. " + "; ".join(parts) + ".", kind="info")

    def _timers_left(self):
        t = [x for x in self.store.get("timers", []) if x["kind"] == "timer"]
        if not t:
            return Reply("Çalışan zamanlayıcı yok.")
        left = int(min(x["at"] for x in t) - self.now().timestamp())
        return Reply(f"{tr.say_duration(max(0, left))} kaldı.")

    def add_timer(self, when: dt.datetime, label: str, kind: str):
        timers = list(self.store.get("timers", []))
        timers.append({"id": f"{time.time():.6f}", "at": when.timestamp(), "label": label, "kind": kind})
        self.store["timers"] = timers
        self.dev.saved()

    def cancel_timers(self, all_: bool) -> int:
        timers = self.store.get("timers", [])
        keep = [t for t in timers if (t["kind"] == "reminder" and not all_)]
        n = len(timers) - len(keep)
        self.store["timers"] = keep
        self.dev.saved()
        return n

    def due(self) -> list[dict]:
        """Timers and reminders whose time has come (removed from the list)."""
        now = self.now().timestamp()
        with self.lock:
            timers = self.store.get("timers", [])
            due = [t for t in timers if t["at"] <= now]
            if due:
                self.store["timers"] = [t for t in timers if t["at"] > now]
                self.dev.saved()
        return due

    # ---------------------------------------------------------------- notes
    def note(self, f, raw):
        notes = list(self.store.get("notes", []))
        if re.search(r"\bnotlari\w* (sil|temizle)", f):
            self.store["notes"] = []
            self.dev.saved()
            return Reply("Notların silindi.", kind="done")
        if re.search(r"\bnotlarimi\b|\bnotlari (oku|goster)", f):
            if not notes:
                return Reply("Hiç notun yok.")
            return Reply(f"{len(notes)} notun var. " + " ".join(f"{i + 1}: {n['text']}." for i, n in enumerate(notes[-5:])),
                         kind="info")
        m = re.search(r"\bnot (?:al|et|ekle)\w*\b[\s:,]*(.*)$", f)
        text = self._restore_words(m.group(1).strip(), raw) if m else ""
        if not text:
            return Reply("Ne not alayım?", ok=False)
        notes.append({"text": text, "at": self.now().timestamp()})
        self.store["notes"] = notes[-200:]
        self.dev.saved()
        return Reply("Not aldım.", kind="done")

    # ---------------------------------------------------------------- numbers
    def calc(self, f, raw):
        m = re.search(r"(\d+(?:[.,]\d+)?)'?\w* yuzde (\d+(?:[.,]\d+)?)", f) or \
            re.search(r"yuzde (\d+(?:[.,]\d+)?)'?\w* ?(?:i|u|si|su)?\b.*?(\d+(?:[.,]\d+)?)", f)
        if m and "yuzde" in f:
            a, b = (float(x.replace(",", ".")) for x in m.groups())
            if f.find("yuzde") < f.find(m.group(1)) and m.re.pattern.startswith("yuzde"):
                a, b = b, a
            return Reply(f"{tr.number_say(a * b / 100)}.")
        m = re.search(r"(\d+(?:[.,]\d+)?)'?\w* karekok\w*|karekok\w* (\d+(?:[.,]\d+)?)", f)
        if m:
            x = float((m.group(1) or m.group(2)).replace(",", "."))
            return Reply(f"{tr.number_say(round(math.sqrt(x), 4))}.")
        m = re.search(r"(\d+(?:[.,]\d+)?)'?\w* karesi", f)
        if m:
            x = float(m.group(1).replace(",", "."))
            return Reply(f"{tr.number_say(x * x)}.")
        expr = f
        for word, op in (("arti", "+"), ("eksi", "-"), ("carpi", "*"), ("bolu", "/"), (" x ", " * ")):
            expr = expr.replace(word, op)
        expr = re.sub(r"(\d),(\d)", r"\1.\2", expr)
        m = re.search(r"[\d.]+(?:\s*[-+*/]\s*[\d.]+)+", expr)
        if not m:
            return None
        e = m.group(0)
        if not re.fullmatch(r"[\d.\s+\-*/]+", e):
            return None
        try:
            v = eval(e, {"__builtins__": {}}, {})  # noqa: S307 - only digits, dots and + - * / reach here
        except ZeroDivisionError:
            return Reply("Sıfıra bölünmez.", ok=False)
        except Exception:
            return None
        return Reply(f"{tr.number_say(round(v, 4))}.")

    CUR = {"dolar": "USD", "usd": "USD", "euro": "EUR", "avro": "EUR", "sterlin": "GBP", "pound": "GBP",
           "frank": "CHF", "yen": "JPY", "ruble": "RUB", "tl": "TRY", "lira": "TRY", "manat": "AZN"}

    def currency(self, f, raw):
        found = [(m.start(), self.CUR[m.group(1)]) for m in re.finditer(r"\b(" + "|".join(self.CUR) + r")\b", f)]
        if not found:
            return None
        amount = 1.0
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*(" + "|".join(self.CUR) + r")\b", f)
        if m:
            amount = float(m.group(1).replace(",", "."))
        codes = [c for _, c in sorted(found)]
        src = codes[0]
        dst = codes[1] if len(codes) > 1 and codes[1] != src else ("TRY" if src != "TRY" else "USD")
        if src == "TRY" and len(codes) == 1:
            src, dst = "USD", "TRY"
        rate = self.dev.rate(src, dst)
        if rate is None:
            return Reply("Kurlara şu an ulaşamıyorum. İnternet bağlı mı?", ok=False, kind="error")
        names = {"USD": "dolar", "EUR": "euro", "GBP": "sterlin", "CHF": "frank", "JPY": "yen", "RUB": "ruble",
                 "TRY": "lira", "AZN": "manat"}
        val = amount * rate
        return Reply(f"{tr.number_say(amount)} {names[src]} {tr.number_say(round(val, 2))} {names[dst]}.")

    # ---------------------------------------------------------------- the world
    WMO = {0: "açık", 1: "çoğunlukla açık", 2: "parçalı bulutlu", 3: "kapalı", 45: "sisli", 48: "kırağılı sis",
           51: "hafif çisenti", 53: "çisenti", 55: "yoğun çisenti", 61: "hafif yağmurlu", 63: "yağmurlu",
           65: "sağanak yağışlı", 66: "dondurucu yağmur", 67: "dondurucu yağmur", 71: "hafif karlı", 73: "karlı",
           75: "yoğun kar yağışlı", 77: "kar taneli", 80: "sağanak geçişli", 81: "sağanaklı", 82: "şiddetli sağanaklı",
           85: "kar sağanaklı", 86: "yoğun kar sağanaklı", 95: "gök gürültülü fırtınalı", 96: "dolu ihtimalli fırtınalı",
           99: "dolulu fırtınalı"}

    def weather(self, f, raw):
        city = None
        m = re.search(r"\b([a-z]+?)'?(?:da|de|ta|te)\b (?:yarin |bugun )?hava", f) or \
            re.search(r"hava\w* ([a-z]+?)'?(?:da|de|ta|te)\b", f)
        if m and m.group(1) not in ("bugun", "yarin", "simdi", "su", "dis", "burada", "bura", "orada", "dun"):
            city = self._restore_words(m.group(1), raw) or m.group(1)
            city = re.sub(r"'.*$", "", city)
            city = city[:1].upper() + city[1:]
        city = city or self.store.get("city") or "İstanbul"
        w = self.dev.weather(city)
        if w is None:
            return Reply(f"{city} için hava durumuna ulaşamadım.", ok=False, kind="error")
        tomorrow = "yarin" in f
        if tomorrow:
            d = w["tomorrow"]
            rain = f", yağış ihtimali yüzde {d['rain']}" if d.get("rain") is not None else ""
            return Reply(f"Yarın {w['name']}'da hava {self.WMO.get(d['code'], 'değişken')}, en yüksek {round(d['max'])}, "
                         f"en düşük {round(d['min'])} derece{rain}.")
        c = w["now"]
        d = w["today"]
        rain = ""
        if d.get("rain") is not None and (re.search(r"yagmur|yagis|semsiye|kar\b", f) or d["rain"] >= 50):
            rain = f" Yağış ihtimali yüzde {d['rain']}."
        return Reply(f"{w['name']}'da şu an {round(c['temp'])} derece, {self.WMO.get(c['code'], 'değişken')}. "
                     f"Bugün en yüksek {round(d['max'])} derece.{rain}")

    def wiki(self, f, raw):
        m = re.search(r"^(.+?)\s+(kimdir|nedir|kim|ne demek|nerede|nerededir|hakkinda)\b", f)
        if not m:
            return None
        topic = self._restore_words(m.group(1), raw) or m.group(1)
        topic = re.sub(r"\b(bana|hakkinda|biraz)\b", "", topic, flags=re.I).strip(" ,.")
        if not topic or len(topic) < 2:
            return None
        s = self.dev.wiki(topic)
        if not s:
            return Reply(f"{topic} hakkında bir şey bulamadım.", ok=False, kind="error")
        return Reply(s, kind="info")


def first_sentences(text: str, n: int = 2, limit: int = 320) -> str:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ])", text.strip())
    out = " ".join(parts[:n])
    return out if len(out) <= limit else out[:limit].rsplit(" ", 1)[0] + "…"


def http_json(url: str, timeout: float = 6):
    req = urllib.request.Request(url, headers={"User-Agent": "Hexora/1.0 (voice assistant)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))
