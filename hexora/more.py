"""Hexora's second set of skills: music by name, windows, files, calendar, news, scores, translation,
units, the morning briefing, system info, Wi-Fi/Bluetooth/dark mode, routines, the screen,
and (only with your own key) free conversation through Gemini.

Mixed into Brain; every skill takes (folded sentence, raw sentence) and returns a Reply or None.
"""

from __future__ import annotations

import datetime as dt
import os
import re
import urllib.parse

from . import turkish as tr
from .reply import Reply, pick

# ------------------------------------------------------------------ units
UNITS = {
    # length (metres)
    "mm": ("len", 0.001), "milimetre": ("len", 0.001), "cm": ("len", 0.01), "santim": ("len", 0.01),
    "santimetre": ("len", 0.01), "metre": ("len", 1.0), "m": ("len", 1.0), "km": ("len", 1000.0),
    "kilometre": ("len", 1000.0), "mil": ("len", 1609.344), "inc": ("len", 0.0254), "inch": ("len", 0.0254),
    "ayak": ("len", 0.3048), "feet": ("len", 0.3048), "fit": ("len", 0.3048), "yarda": ("len", 0.9144),
    # mass (kg)
    "gram": ("mass", 0.001), "gr": ("mass", 0.001), "kg": ("mass", 1.0), "kilo": ("mass", 1.0),
    "kilogram": ("mass", 1.0), "ton": ("mass", 1000.0), "pound": ("mass", 0.45359237),
    "libre": ("mass", 0.45359237), "ons": ("mass", 0.0283495),
    # volume (litres)
    "ml": ("vol", 0.001), "mililitre": ("vol", 0.001), "litre": ("vol", 1.0), "lt": ("vol", 1.0),
    "galon": ("vol", 3.78541), "bardak": ("vol", 0.2),
    # data (bytes)
    "kb": ("data", 1e3), "kilobayt": ("data", 1e3), "mb": ("data", 1e6), "megabayt": ("data", 1e6),
    "gb": ("data", 1e9), "gigabayt": ("data", 1e9), "tb": ("data", 1e12), "terabayt": ("data", 1e12),
    # speed (m/s)
    "km/sa": ("speed", 1 / 3.6), "kmh": ("speed", 1 / 3.6), "mph": ("speed", 0.44704),
    # temperature (special)
    "derece": ("temp", "c"), "santigrat": ("temp", "c"), "celsius": ("temp", "c"),
    "fahrenhayt": ("temp", "f"), "fahrenheit": ("temp", "f"), "kelvin": ("temp", "k"),
}
UNIT_NAMES = {"len": "", "mass": "", "vol": "", "data": "", "speed": "", "temp": ""}
UNIT_RE = "|".join(sorted((re.escape(u) for u in UNITS), key=len, reverse=True))

LANGS = {"ingilizce": "en", "almanca": "de", "fransizca": "fr", "ispanyolca": "es", "italyanca": "it",
         "rusca": "ru", "arapca": "ar", "japonca": "ja", "korece": "ko", "cince": "zh", "turkce": "tr",
         "portekizce": "pt", "hollandaca": "nl", "yunanca": "el", "farsca": "fa", "azerice": "az"}
LANG_SAY = {"en": "İngilizcesi", "de": "Almancası", "fr": "Fransızcası", "es": "İspanyolcası", "it": "İtalyancası",
            "ru": "Rusçası", "ar": "Arapçası", "ja": "Japoncası", "ko": "Korecesi", "zh": "Çincesi", "tr": "Türkçesi",
            "pt": "Portekizcesi", "nl": "Hollandacası", "el": "Yunancası", "fa": "Farsçası", "az": "Azericesi"}

TEAMS = {"galatasaray": "Galatasaray", "gs": "Galatasaray", "cimbom": "Galatasaray",
         "fenerbahce": "Fenerbahçe", "fener": "Fenerbahçe", "fb": "Fenerbahçe",
         "besiktas": "Beşiktaş", "bjk": "Beşiktaş", "kartal": "Beşiktaş", "trabzonspor": "Trabzonspor",
         "trabzon": "Trabzonspor", "basaksehir": "Başakşehir", "goztepe": "Göztepe", "samsunspor": "Samsunspor",
         "kasimpasa": "Kasımpaşa", "konyaspor": "Konyaspor", "antalyaspor": "Antalyaspor", "alanyaspor": "Alanyaspor",
         "rizespor": "Rizespor", "sivasspor": "Sivasspor", "kayserispor": "Kayserispor", "eyupspor": "Eyüpspor",
         "real madrid": "Real Madrid", "barcelona": "Barcelona", "barselona": "Barcelona", "liverpool": "Liverpool",
         "arsenal": "Arsenal", "manchester city": "Manchester City", "chelsea": "Chelsea",
         "manchester united": "Manchester United", "bayern": "Bayern", "juventus": "Juventus", "milan": "Milan",
         "inter": "Inter", "psg": "Paris Saint-Germain", "tottenham": "Tottenham"}

DAY_WORDS = {"pazartesi": 0, "sali": 1, "carsamba": 2, "persembe": 3, "cuma": 4, "cumartesi": 5, "pazar": 6}
FILE_TYPES = {"pdf": (".pdf",), "word": (".docx", ".doc"), "belge": (".docx", ".doc", ".pdf", ".txt", ".odt"),
              "excel": (".xlsx", ".xls", ".csv"), "tablo": (".xlsx", ".xls", ".csv"),
              "sunum": (".pptx", ".ppt"), "powerpoint": (".pptx", ".ppt"),
              "resim": (".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif"),
              "fotograf": (".jpg", ".jpeg", ".png", ".heic", ".webp"), "foto": (".jpg", ".jpeg", ".png", ".heic"),
              "video": (".mp4", ".mov", ".mkv", ".avi", ".webm"), "muzik": (".mp3", ".wav", ".flac", ".m4a"),
              "zip": (".zip", ".rar", ".7z"), "arsiv": (".zip", ".rar", ".7z"), "kurulum": (".exe", ".msi")}
FOLDERS = {"indirilenler": "downloads", "indirilen": "downloads", "downloads": "downloads", "masaustu": "desktop",
           "belgeler": "documents", "belgelerim": "documents", "resimler": "pictures", "videolar": "videos",
           "muzikler": "music", "muzik klasoru": "music"}


class MoreSkills:
    """Mixed into Brain. Uses self.dev, self.store, self.now, Reply, pick, OK."""

    def more_skills(self):
        return [
            (self.routine, r"^her (gun|sabah|aksam|gece|hafta ici|hafta sonu|pazartesi|sali|carsamba|persembe|cuma|cumartesi|pazar)\w*\b|\brutin\w*\b"),
            (self.briefing, r"\b(gunun ozeti|sabah ozeti|gunluk ozet|bugun neler var|gunaydin)\b"),
            (self.calendar, r"\btakvim\w*\b|\bneyim var\b|\bprogramim\w*\b|\betkinli[kg]\w*\b|\brandevu\w*\b|\bajanda\w*\b"),
            (self.translate, r"\b(" + "|".join(LANGS) + r")\w*\b.*\b(ne demek|nasil denir|nasil soylenir|cevir|soylenir|denir)\b|\bcevir\b|\b\w+(cesi|cası|casi|cesi|cesini|casini)\b$"),
            (self.units, r"\d+(?:[.,]\d+)?\s*(?:" + UNIT_RE + r")\b.*\b(kac|ne kadar|eder|yapar|cevir)\b"),
            (self.news, r"\b(haber\w*|gundem\w*|manset\w*)\b"),
            (self.scores, r"\b(mac\w*|skor\w*|puan durumu|kac kac|kazandi mi|yendi mi|golu?)\b"),
            (self.sysinfo, r"\b(pil\w*|batarya\w*|sarj\w*|ram\w*|bellek\w*|islemci\w*|cpu|disk\w*|depolama|internet hiz\w*|hiz testi|neden yavas|kasiyor|yavasladi|sistem durumu)\b"),
            (self.toggles, r"\b(wi[ -]?fi\w*|vayfay\w*|kablosuz|bluetooth\w*|blutut\w*|gece isi[gk]\w*|rahatsiz etmeyin|odak modu\w*|karanlik mod\w*|koyu mod\w*|aydinlik mod\w*|acik mod\w*|koyu tema\w*|acik tema\w*)\b"),
            (self.screen_peek, r"\bekran\w* (goster|ne var|neler var|gorunuyor)|\bekranda ne\b"),
            (self.windows, r"\b(sola|saga) (yasla|al|tasi|yapistir)|\bpencere\w* (buyut|kucult|tam ekran|simge)|\btam ekran yap\b|\b\S+'?(a|e|ya|ye|na|ne) (gec|don)\b"),
            (self.files, r"\b(dosya\w*|pdf\w*|belge\w*|klasor\w*|indirilen\w*|masaustu\w*|resim\w*|fotograf\w*|foto\w*|video\w*|sunum\w*|excel\w*|word\w*|zip\w*)\b.*\b(ac|bul|goster|nerede)\b"),
            (self.play_music, r"\b(cal|oynat|dinlet|ac)$"),
            (self.home, r"\b(isi[gk]\w*|lamba\w*|avize\w*|priz\w*|klima\w*|perde\w*|panjur\w*|vantilator\w*)\b"),
            (self.messages, r"\b(yaz|gonder|at|de|soyle)$|\b(mesaj|mail|e ?posta|whatsapp)\w*\b"),
            (self.file_ai, r"\b(ozetle|ozetini|tablo cikar|madde madde|ne anlatiyor)\b"),
            (self.screen_ai, r"\bekran\w* (ne yaziyor|acikla|anlat|ozetle|ne goruyorsun|ne diyor|cevir)|\bekrandaki\b|\bbu (grafik|tablo|hata|resim|sayfa)\w* (ne|acikla|anlat)"),
            (self.docs_ai, r"^(belgelerime|belgelerimde|dosyalarimda|dosyalarima|belgelerim)\b"),
        ]

    # ---------------------------------------------------------------- music by name
    def play_music(self, f, raw):
        m = re.search(r"^(.+?) (?:sarkisini |sarkisi |parcasini |sarki |sarkiyi )?(cal|oynat|dinlet|ac)$", f)
        if not m:
            return None
        q = m.group(1)
        q = re.sub(r"\b(bana|bir|biraz|lutfen|sarkisini|sarkisi|parcasini|muzik|sarki|bi)\b", " ", q)
        q = re.sub(r"'?(dan|den|tan|ten|nin|nun|in|un|ın)\b", " ", q)
        q = re.sub(r"\s+", " ", q).strip()
        if not q or q in ("muzik", "sarki", "radyo") or len(q) < 3:
            return None
        # only when it isn't an app ("spotify ac") or a site ("youtube ac")
        if f.endswith(" ac"):
            from .brain import SITES, resolve_app
            if resolve_app(q, self.dev.app_names()) or q in SITES:
                return None
            if not re.search(r"\b(sarki|parca|muzik|klip|album)\w*\b|'?(dan|den|tan|ten)\b", f):
                return None
        label = re.sub(r"(?i)\s*\b(şarkısını|sarkisini|şarkısı|parçasını|şarkıyı|bana|bir|lütfen)\b", " ", raw)
        label = re.sub(r"(?i)\s*\b(çal|cal|oynat|dinlet|aç|ac)\s*[.!]*$", "", label)
        label = re.sub(r"(?i)'?(dan|den|tan|ten|nın|nin|nun|nün)\b", " ", label)
        label = re.sub(r"\s+", " ", label).strip(" ,.'") or q
        if self.dev.play_song(label):
            return Reply(f"{label} çalınıyor.", kind="done")
        return Reply(f"{label} bulunamadı.", ok=False, kind="error")

    # ---------------------------------------------------------------- windows
    def windows(self, f, raw):
        if re.search(r"\b(sarki|parca|sonraki|onceki|muzi)\w*", f):
            return None
        m = re.search(r"^(.*?)\s*\b(sola|saga) (yasla|al|tasi|yapistir)", f)
        if m:
            app = self._app_or_none(m.group(1))
            ok = self.dev.snap(app, "left" if m.group(2) == "sola" else "right")
            return Reply(pick(self.ok_words()) if ok else "Pencereyi bulamadım.", ok=ok, kind="done")
        m = re.search(r"^(.*?)\s*\bpencere\w* (buyut|kucult|tam ekran|simge)|^(.*?)\s*\btam ekran yap\b", f)
        if m:
            app = self._app_or_none(m.group(1) or m.group(3) or "")
            how = "max" if "buyut" in f or "tam ekran" in f else "min"
            ok = self.dev.snap(app, how)
            return Reply(pick(self.ok_words()) if ok else "Pencereyi bulamadım.", ok=ok, kind="done")
        m = re.search(r"^(.+?)'?(?:a|e|ya|ye|na|ne) (gec|don)$", f)
        if m:
            name = self._clean_name(m.group(1))
            from .brain import resolve_app
            app = resolve_app(name, self.dev.app_names()) or name
            if self.dev.focus(app):
                return Reply(f"{self.dev.app_title(app)}.", kind="done")
            return Reply(f"Açık bir {self.dev.app_title(app)} penceresi yok.", ok=False, kind="error")
        return None

    def _app_or_none(self, s: str):
        s = self._clean_name(re.sub(r"\b(bu|pencereyi|pencere|ekrani)\b", "", s))
        if not s:
            return None
        from .brain import resolve_app
        return resolve_app(s, self.dev.app_names()) or s

    # ---------------------------------------------------------------- files
    def files(self, f, raw):
        if re.search(r"\bgezgin\w*\b", f):
            return None
        for word, folder in FOLDERS.items():
            if re.search(r"\b" + word + r"\w*\b (klasor\w* )?(ac|goster)$", f) and "son" not in f.split():
                ok = self.dev.open_folder(folder)
                return Reply("Açılıyor." if ok else "Klasörü bulamadım.", ok=ok, kind="done")
        kinds = ()
        for word, exts in FILE_TYPES.items():
            if re.search(r"\b" + word + r"\w*\b", f):
                kinds = exts
                break
        where = "downloads" if re.search(r"\bindirdi\w*", f) else None
        for word, folder in FOLDERS.items():
            if re.search(r"\b" + word + r"\w*\b", f):
                where = folder
                break
        since = None
        now = self.now()
        if re.search(r"\b(dunku|dun)\b", f):
            since = (dt.datetime.combine(now.date() - dt.timedelta(days=1), dt.time()), dt.datetime.combine(now.date(), dt.time()))
        elif re.search(r"\bbugunku|bugun\b", f):
            since = (dt.datetime.combine(now.date(), dt.time()), now + dt.timedelta(days=1))
        elif re.search(r"\b(bu hafta|haftanin)\b", f):
            since = (now - dt.timedelta(days=7), now + dt.timedelta(days=1))
        name = ""
        m = re.search(r"(?:icinde |adinda |isimli |adli )?(\S+(?: \S+)?) (?:diye bir|adli|isimli|adinda) ", f)
        if m:
            name = m.group(1)
        else:
            m = re.search(r"^(.+?) (?:dosya\w*|pdf\w*|belge\w*|resm\w*|resim\w*|fotograf\w*|foto\w*|video\w*|sunum\w*|tablo\w*|excel\w*|word\w*) (?:ac|bul|goster)", f)
            if m:
                stop = ("son", "en", "dunku", "bugunku", "bu", "hafta", "haftanin", "gecen", "bir", "su", "yeni",
                        "dun", "bugun", "acik", "kaydettigim", "aldigim", "cektigim", "yaptigim", "olusturdugum")
                words = [w for w in m.group(1).split() if w not in stop
                         and not w.startswith(("indirilen", "indirdi", "masaust", "belgeler", "resimler"))]
                name = " ".join(words)
        hit = self.dev.find_file(name=name, exts=kinds, folder=where, between=since)
        if not hit:
            return Reply("Böyle bir dosya bulamadım.", ok=False, kind="error")
        if re.search(r"\bnerede\b", f):
            return Reply(f"{hit['name']}, {hit['folder']} klasöründe.")
        self.dev.open_path(hit["path"])
        return Reply(f"{hit['name']} açılıyor.", kind="done")

    # ---------------------------------------------------------------- calendar
    def calendar(self, f, raw):
        now = self.now()
        if re.search(r"\b(ekle|koy|kaydet|olustur|yaz)\b", f):
            c = tr.clock(f, now)
            if not c:
                return Reply("Ne zaman? Mesela 'yarın saat üçte dişçi randevusu ekle'.", ok=False)
            when, span = c
            what = f
            for piece in (span, "takvime", "takvimime", "takvim", "ekle", "koy", "kaydet", "olustur", "etkinlik",
                          "saat", "bir", "yaz"):
                what = re.sub(r"\b" + re.escape(piece) + r"\b", " ", what)
            what = re.sub(r"\b\d{1,2}([:.]\d{2})?'?\w*\b", " ", what)
            what = re.sub(r"\s+", " ", what).strip(" ,.") or "Etkinlik"
            what = self._restore_words(what, raw) or what
            what = what[:1].upper() + what[1:]
            events = list(self.store.get("events", []))
            events.append({"at": when.timestamp(), "title": what})
            self.store["events"] = events[-500:]
            # a reminder 15 minutes before
            self.add_timer(when - dt.timedelta(minutes=15), f"15 dakika sonra: {what}", kind="reminder")
            self.dev.saved()
            if self.store.get("google_calendar_links", True):
                self.dev.add_to_google_calendar(what, when)
            return Reply(f"{tr.say_time(when, now)} için takvime ekledim: {what}.", kind="done")
        day = now.date()
        if "yarin" in f:
            day = day + dt.timedelta(days=1)
        for name, wd in DAY_WORDS.items():
            if re.search(r"\b" + name + r"\b", f):
                day = now.date() + dt.timedelta(days=(wd - now.weekday()) % 7 or 7)
        items = self.day_events(day)
        when = "Bugün" if day == now.date() else "Yarın" if day == now.date() + dt.timedelta(days=1) else \
            tr.DAYS[day.weekday()]
        if not items:
            return Reply(f"{when} takviminde bir şey yok.")
        parts = [f"{e['time']} {e['title']}" if e["time"] else e["title"] for e in items[:6]]
        return Reply(f"{when} {len(items)} şey var: " + "; ".join(parts) + ".", kind="info")

    def day_events(self, day: dt.date) -> list[dict]:
        out = []
        for e in self.store.get("events", []):
            t = dt.datetime.fromtimestamp(e["at"])
            if t.date() == day:
                out.append({"sort": t, "time": t.strftime("%H:%M"), "title": e["title"]})
        for e in self.dev.ics_events(self.store.get("ics_urls", []), day):
            out.append(e)
        return sorted(out, key=lambda e: e["sort"])

    # ---------------------------------------------------------------- routines
    def routine(self, f, raw):
        if re.search(r"\brutin\w* (oku|listele|neler|goster)|\brutinlerim\b", f):
            rs = self.store.get("routines", [])
            if not rs:
                return Reply("Kurulu rutinin yok.")
            return Reply(f"{len(rs)} rutinin var: " + "; ".join(f"{r['when_say']} {r['time']}: {r['say']}" for r in rs) + ".",
                         kind="info")
        if re.search(r"\brutin\w* (sil|kaldir|temizle)", f):
            self.store["routines"] = []
            self.dev.saved()
            return Reply("Rutinlerin silindi.", kind="done")
        m = re.match(r"^her (gun|sabah|aksam|gece|hafta ici|hafta sonu|pazartesi|sali|carsamba|persembe|cuma|cumartesi|pazar)\w*\s+(.*)$", f)
        if not m:
            return None
        when_word, rest = m.group(1), m.group(2)
        days = {"hafta ici": [0, 1, 2, 3, 4], "hafta sonu": [5, 6]}.get(when_word)
        if days is None:
            days = [DAY_WORDS[when_word]] if when_word in DAY_WORDS else list(range(7))
        base = {"sabah": "09:00", "aksam": "19:00", "gece": "23:00"}.get(when_word)
        cm = re.search(r"(?:saat\s*)?\b(\d{1,2})(?:[:.](\d{2}))?'?\w*\b", rest)
        if cm and int(cm.group(1)) < 24:
            h, mi = int(cm.group(1)), int(cm.group(2) or 0)
            if when_word in ("aksam", "gece") and h < 12:
                h += 12
            time_s = f"{h:02d}:{mi:02d}"
            rest = (rest[:cm.start()] + rest[cm.end():]).strip()
        elif base:
            time_s = base
        else:
            return Reply("Saat kaçta? Mesela 'her sabah 9'da iş modunu aç'.", ok=False)
        rest = re.sub(r"^(saat\s*)", "", rest).strip()
        rest = re.sub(r"\b(bana|lutfen)\b", "", rest).strip(" ,.")
        if not rest:
            return Reply("Ne yapayım?", ok=False)
        say = self._restore_words(rest, raw) or rest
        say_clean = re.sub(r"\bmodu(?:nu)? (?:ac|baslat|calistir)$", "modu", tr.fold(say))
        rs = list(self.store.get("routines", []))
        when_say = {"gun": "Her gün", "sabah": "Her sabah", "aksam": "Her akşam", "gece": "Her gece",
                    "hafta ici": "Hafta içi her gün", "hafta sonu": "Hafta sonları"}.get(when_word, f"Her {when_word}")
        rs.append({"days": days, "time": time_s, "say": say_clean if "modu" in say_clean else say, "when_say": when_say,
                   "last": ""})
        self.store["routines"] = rs
        self.dev.saved()
        return Reply(f"Tamam. {when_say} {time_s}'da: {say}.", kind="done")

    def due_routines(self) -> list[str]:
        """Sentences to run now (each routine once per day at its minute)."""
        now = self.now()
        out = []
        changed = False
        for r in self.store.get("routines", []):
            if now.weekday() in r["days"] and now.strftime("%H:%M") == r["time"] and r.get("last") != now.date().isoformat():
                r["last"] = now.date().isoformat()
                out.append(r["say"])
                changed = True
        if changed:
            self.dev.saved()
        return out

    # ---------------------------------------------------------------- the world
    def news(self, f, raw):
        items = self.dev.news(5)
        if not items:
            return Reply("Haberlere şu an ulaşamıyorum.", ok=False, kind="error")
        return Reply("Gündemden başlıklar: " + " ".join(f"{i + 1}. {t.rstrip('.')}." for i, t in enumerate(items)),
                     kind="info")

    def scores(self, f, raw):
        team = None
        for key in sorted(TEAMS, key=len, reverse=True):
            if re.search(r"\b" + re.escape(key) + r"\w*\b", f):
                team = TEAMS[key]
                break
        if team is None and not re.search(r"\b(super lig|mac sonuc|maclar)\w*", f):
            return None
        r = self.dev.score(team)
        if not r:
            return Reply(f"{team or 'Maç'} için bir sonuç bulamadım.", ok=False, kind="error")
        return Reply(r, kind="info")

    def translate(self, f, raw):
        target = "en"
        for name, code in LANGS.items():
            if re.search(r"\b" + name + r"\w*\b", f) or re.search(r"\b\w+" + name[:-1] + r"(si|sı|sini|sını)?\b", f):
                target = code
                break
        m = re.search(r"\b(\w+)(?:cesi|casi|cesini|casini)$", f)
        text = ""
        mm = re.match(r"^(.+?)\s+(?:" + "|".join(LANGS) + r")\w*\s+(?:ne demek|nasil denir|nasil soylenir|soylenir|denir)", f)
        if mm:
            text = mm.group(1)
        else:
            mm = re.match(r"^(.+?)'?(?:yi|yu|i|u|ı|ü)?\s+(?:" + "|".join(LANGS) + r")\w*\s+cevir", f)
            if mm:
                text = mm.group(1)
            elif m:
                text = f[: m.start()].strip()
                suf = m.group(1).lower()
                for name, code in LANGS.items():
                    if name.startswith(suf[:4]):
                        target = code
        if re.search(r"\bpano\w*\b|\bkopyaladi", f):
            text = self.dev.clipboard_text()[:500]
        text = self._restore_words(text.strip(" '"), raw) if text else ""
        text = re.sub(r"'$", "", text).strip()
        if not text:
            return None
        out = self.dev.translate(text, target)
        if not out:
            return Reply("Çeviri servisine ulaşamadım.", ok=False, kind="error")
        return Reply(f"{text} {LANG_SAY.get(target, '')}: {out}", data={"copy": out})

    def units(self, f, raw):
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*(" + UNIT_RE + r")\b\w*.*?\b(" + UNIT_RE + r")\b", f)
        if not m:
            return None
        x = float(m.group(1).replace(",", "."))
        a, b = UNITS.get(m.group(2)), UNITS.get(m.group(3))
        if not a or not b or a[0] != b[0]:
            return None
        if a[0] == "temp":
            c = {"c": x, "f": (x - 32) * 5 / 9, "k": x - 273.15}[a[1]]
            y = {"c": c, "f": c * 9 / 5 + 32, "k": c + 273.15}[b[1]]
        else:
            y = x * a[1] / b[1]
        y = round(y, 2 if abs(y) < 100 else 1)
        return Reply(f"{tr.number_say(x)} {m.group(2)} {tr.number_say(y)} {m.group(3)}.")

    def briefing(self, f, raw):
        now = self.now()
        name = self.store.get("user_name")
        hello = ("Günaydın" if 5 <= now.hour < 12 else "Merhaba") + (f" {name}" if name else "") + "."
        parts = [hello, f"Bugün {tr.say_date(now.date())}."]
        try:
            w = self.dev.weather(self.store.get("city") or "İstanbul")
            if w:
                from .brain import Brain
                d = w["today"]
                parts.append(f"{w['name']}'da hava {Brain.WMO.get(d['code'], 'değişken')}, en yüksek {round(d['max'])} derece.")
        except Exception:
            pass
        ev = self.day_events(now.date())
        if ev:
            parts.append(f"Takviminde {len(ev)} şey var, ilki {ev[0]['time']} {ev[0]['title']}.".replace("  ", " "))
        today = [t for t in self.store.get("timers", []) if dt.datetime.fromtimestamp(t["at"]).date() == now.date()]
        if today:
            parts.append(f"{len(today)} hatırlatıcın var.")
        rate = self.dev.rate("USD", "TRY")
        if rate:
            parts.append(f"Dolar {tr.number_say(round(rate, 2))} lira.")
        parts.append("Güzel bir gün olsun!" if self.persona() != "ciddi" else "")
        return Reply(" ".join(p for p in parts if p), kind="info")

    def sysinfo(self, f, raw):
        if re.search(r"\b(internet hiz\w*|hiz testi)\b", f):
            r = self.dev.speed_test()
            if not r:
                return Reply("Hız ölçülemedi. İnternet bağlı mı?", ok=False, kind="error")
            return Reply(f"İndirme hızın yaklaşık {r['mbps']:.0f} megabit, gecikme {r['ping']:.0f} milisaniye.")
        info = self.dev.system_info()
        if not info:
            return Reply("Sistem bilgisine ulaşamadım.", ok=False, kind="error")
        if re.search(r"\b(pil|batarya|sarj)\w*", f):
            b = info.get("battery")
            if not b:
                return Reply("Bu bilgisayarda pil yok, prize bağlı çalışıyor.")
            state = "şarj oluyor" if b["plugged"] else (f"yaklaşık {tr.say_duration(b['left'])} yeter" if b.get("left") else "prizde değil")
            return Reply(f"Pil yüzde {b['percent']}, {state}.")
        if re.search(r"\b(ram|bellek)\w*", f):
            return Reply(f"Belleğin yüzde {info['ram']}'i dolu, {info['ram_free']:.1f} gigabayt boş.")
        if re.search(r"\b(islemci|cpu)\w*", f):
            return Reply(f"İşlemci yüzde {info['cpu']} çalışıyor.")
        if re.search(r"\b(disk|depolama)\w*", f):
            return Reply(f"C sürücüsünde {info['disk_free']:.0f} gigabayt boş yer var.")
        if re.search(r"\b(yavas|kasiyor|yavasladi)\w*", f):
            top = info.get("top") or []
            if not top:
                return Reply(f"İşlemci yüzde {info['cpu']}, bellek yüzde {info['ram']}. Her şey normal görünüyor.")
            names = ", ".join(t["name"] for t in top[:3])
            return Reply(f"İşlemci yüzde {info['cpu']}, bellek yüzde {info['ram']}. En çok yükü {names} bindiriyor.")
        return Reply(f"İşlemci yüzde {info['cpu']}, bellek yüzde {info['ram']}, diskte {info['disk_free']:.0f} gigabayt boş.")

    def toggles(self, f, raw):
        on = not re.search(r"\b(kapat|kapa|devre disi|durdur)\b", f)
        if not re.search(r"\b(ac|kapat|kapa|aktif|devre disi|etkinlestir|baslat|durdur|yap|gec)\b", f):
            return None
        if re.search(r"\b(wi[ -]?fi|vayfay|kablosuz)\w*", f):
            r = self.dev.radio("wifi", on)
        elif re.search(r"\b(bluetooth|blutut)\w*", f):
            r = self.dev.radio("bluetooth", on)
        elif re.search(r"\b(karanlik|koyu)\b", f):
            r = self.dev.dark_mode(on)
        elif re.search(r"\b(aydinlik|acik) (mod|tema)", f):
            r = self.dev.dark_mode(not on if re.search(r"\bkapat\b", f) else False)
        elif re.search(r"\bgece isi", f):
            r = self.dev.open_settings("nightlight")
            return Reply("Gece ışığı ayarını açtım; tek tıkla açıp kapatabilirsin." if r else "Ayarı açamadım.", ok=r)
        else:
            r = self.dev.open_settings("focus")
            return Reply("Rahatsız etmeyin ayarını açtım." if r else "Ayarı açamadım.", ok=r)
        if r is True:
            return Reply(pick(self.ok_words()), kind="done")
        if r == "settings":
            return Reply("Windows buna izin vermedi; ilgili ayarı açtım.", kind="done")
        return Reply("Bunu değiştiremedim.", ok=False, kind="error")

    def screen_peek(self, f, raw):
        path = self.dev.screenshot()
        if not path:
            return Reply("Ekranı alamadım.", ok=False, kind="error")
        return Reply("Ekran şu an böyle görünüyor.", kind="done", data={"image": path})

    # ---------------------------------------------------------------- free conversation
    def ai_provider(self) -> str:
        """'local' (Ollama on this PC, free), 'gemini' (the user's own key) or 'off'."""
        p = self.store.get("ai", "local")
        if p == "gemini" and not self.store.get("gemini_key"):
            return "off"
        return p

    def chat_ai(self, raw: str, intent: str = "") -> "Reply | None":
        provider = self.ai_provider()
        if provider == "off":
            return None
        text = raw
        if intent:
            clip = self.dev.clipboard_text()[:6000]
            if not clip:
                return Reply("Panoda yazı yok.", ok=False)
            text = {"ozetle": "Şu metni Türkçe, kısa ve maddesiz özetle:\n\n",
                    "duzelt": "Şu metnin yazım ve dil bilgisi hatalarını düzelt, sadece düzeltilmiş metni yaz:\n\n",
                    "cevapla": "Şu mesaja kibar, kısa bir cevap yaz:\n\n"}[intent] + clip
        hist = getattr(self, "ai_history", [])
        if provider == "local":
            out = self.dev.local_chat(self.store.get("local_model", "gemma3:4b"), self.store.get("user_name", ""),
                                      self.persona(), [] if intent else hist, text)
            if out is None:
                return None if not intent else Reply(
                    "Yapay zeka şu an hazır değil. Ayarlar › Yapay zeka'dan kurabilirsin.", ok=False, kind="error")
        else:
            out = self.dev.gemini(self.store["gemini_key"], self.store.get("gemini_model", "gemini-2.5-flash"), text,
                                  self.store.get("user_name", ""), self.persona())
            if not out:
                return Reply("Gemini'ye ulaşamadım. Anahtar doğru mu?", ok=False, kind="error")
        if not intent:  # remember the last few turns, so follow-up questions make sense
            self.ai_history = (hist + [{"role": "user", "content": raw}, {"role": "assistant", "content": out}])[-8:]
            acted = self.run_agent_commands(out)
            if acted is not None:
                return acted
        return Reply(out, kind="info", data={"copy": out} if intent else {"ai": provider})

    # the AI may ask Hexora to do things; these it may never do on its own
    AGENT_BLOCKED = {"power", "type_text", "cancel_shutdown", "routine", "note", "messages", "home"}

    def run_agent_commands(self, out: str):
        cmds = [c.strip(" .'\"") for c in re.findall(r"(?im)^\s*KOMUT\s*:\s*(.+)$", out)][:3]
        if not cmds:
            return None
        said = []
        for c in cmds:
            f = tr.words_to_digits(tr.fold(c))
            which = self._which(f)
            if not which or which in self.AGENT_BLOCKED:
                said.append(f"“{c}” komutunu güvenlik için yapmadım.")
                continue
            r = self.ask(c, _depth=1)
            said.append(r.text)
        rest = re.sub(r"(?im)^\s*KOMUT\s*:.*$", "", out).strip()
        return Reply(" ".join(([rest] if rest else []) + said), kind="done", data={"agent": cmds})

    # ---------------------------------------------------------------- smart home
    def home(self, f, raw):
        devs = self.dev.home_devices()
        if not devs:
            return Reply("Henüz akıllı ev bağlamadın. Akıllı ev sayfasından Philips Hue ya da Home Assistant ekleyebilirsin.",
                         ok=False)
        kind_words = r"(isi[gk]\w*|lamba\w*|avize\w*|priz\w*|klima\w*|perde\w*|panjur\w*|fan\w*|vantilator\w*|tv|televizyon\w*)"
        m = re.search(r"^(.*?)\s*\b" + kind_words, f)
        place = self._clean_name(m.group(1)) if m else ""
        place = re.sub(r"\b(tum|butun|evdeki|bu|odanin|odadaki)\b", "", place).strip()
        place = re.sub(r"'?(daki|deki|taki|teki|nin|nın|in|un)$", "", place)
        noun = m.group(2) if m else ""
        targets = []
        if place:
            for d in devs:
                n = tr.fold(d["name"])
                if place in n or n in place or any(len(w) > 2 and w in n for w in place.split()):
                    targets.append(d)
        if not targets:
            want = "climate" if noun.startswith("klima") else "switch" if re.match(r"(priz|perde|panjur|fan|vantilator|tv|televizyon)", noun) else "light"
            rooms = [d for d in devs if d["kind"] == "room"]
            targets = rooms if want == "light" and rooms and not place else [d for d in devs if d["kind"] == want]
            if want == "light" and not targets:
                targets = [d for d in devs if d["kind"] in ("light", "room")]
        if not targets:
            return Reply("Böyle bir cihaz bulamadım.", ok=False, kind="error")
        on = None if not re.search(r"\b(ac|yak|calistir)\b", f) else True
        if re.search(r"\b(kapat|sondur|kapa|durdur)\b", f):
            on = False
        bri = None
        mb = re.search(r"(?:yuzde )?(\d{1,3})\b(?! derece)", f)
        if mb and "derece" not in f:
            bri = max(0, min(100, int(mb.group(1))))
        elif re.search(r"\b(kis|azalt|karart|dusur)\b", f):
            bri = 30
        elif re.search(r"\b(artir|arttir|aydinlat|tam)\b", f):
            bri = 100
        color = next((c for c in ("kirmizi", "mavi", "yesil", "sari", "turuncu", "mor", "pembe", "beyaz", "sicak",
                                  "soguk", "turkuaz", "lacivert") if re.search(r"\b" + c + r"\w*\b", f)), None)
        temp = None
        mt = re.search(r"(\d{2})\s*derece", f)
        if mt:
            temp = float(mt.group(1))
        if on is None and bri is None and color is None and temp is None:
            on = True
        n = self.dev.home_set([d["id"] for d in targets], on=on, bri=bri, color=color, temp=temp)
        if not n:
            return Reply("Cihazlara ulaşamadım.", ok=False, kind="error")
        what = targets[0]["name"] if len(targets) == 1 else f"{len(targets)} cihaz"
        if temp is not None:
            return Reply(f"{what} {int(temp)} dereceye ayarlandı.", kind="done")
        if on is False:
            return Reply(f"{what} kapatıldı.", kind="done")
        if bri is not None:
            return Reply(f"{what} yüzde {bri}.", kind="done")
        return Reply(f"{what} açıldı." if not color else f"{what} artık {color.replace('i', 'ı', 0)} renkte.", kind="done")

    # ---------------------------------------------------------------- messages to people you know
    def messages(self, f, raw):
        contacts = self.store.get("contacts", [])
        if not contacts:
            return None
        mail = bool(re.search(r"\b(mail|e ?posta|eposta|e-posta)\w*\b", f))
        # the first one or two words are the person, with a dative ending: "anneme", "Ahmet'e", "Ayşe Hanım'a"
        best = None
        for c in contacts:
            cn = tr.fold(c.get("name", ""))
            if not cn:
                continue
            words_ = f.split()
            for k in (1, 2, 3):
                head = " ".join(words_[:k])
                base = re.sub(r"'?(ya|ye|a|e|na|ne)$", "", head)
                base = re.sub(r"(m)$", "", base) if cn.endswith("m") is False and base.endswith("m") and base[:-1] == cn else base
                if base == cn or head == cn or (cn.endswith("m") and base == cn[:-1] + "m") or base + "m" == cn:
                    if best is None or k > best[1]:
                        best = (c, k)
        if not best:
            return None
        c, k = best
        raw_words = raw.split()
        body = " ".join(raw_words[k:])
        body = re.sub(r"(?i)^\s*(mesaj|mail|e-?posta)\s+(at|gönder|yaz)\s*[:,]?\s*", "", body)
        body = re.sub(r"(?i)^\s*(whatsapp'?tan|whatsapptan|mesaj(la)?|mail(le)?|e-?posta(yla)?|bir)\s+", "", body)
        body = re.sub(r"(?i)\s+(diye\s+)?(yaz|gönder|at|de|söyle)\s*[.!]*$", "", body).strip(" :,'\"“”")
        if not body:
            return Reply(f"{c['name']} için ne yazayım?", ok=False)
        if mail or not c.get("phone"):
            if not c.get("email"):
                return Reply(f"{c['name']} için kayıtlı e-posta ya da telefon yok.", ok=False)
            self.dev.draft_mail(c["email"], body)
            return Reply(f"{c['name']} için e-posta hazır. Kontrol edip gönder.", kind="done")
        self.dev.draft_whatsapp(c["phone"], body)
        return Reply(f"{c['name']} için WhatsApp mesajı hazır. Göndermek için Enter'a bas.", kind="done")

    # ---------------------------------------------------------------- reading files, the screen, your documents
    def _ai_text(self, prompt: str, image: str | None = None) -> "str | None":
        provider = self.ai_provider()
        if provider == "local":
            return self.dev.local_chat(self.store.get("local_model", "gemma3:4b"), self.store.get("user_name", ""),
                                       self.persona(), [], prompt, image=image, agent=False)
        if provider == "gemini":
            return self.dev.gemini(self.store["gemini_key"], self.store.get("gemini_model", "gemini-2.5-flash"), prompt,
                                   self.store.get("user_name", ""), self.persona(), image=image, agent=False)
        return None

    def file_ai(self, f, raw):
        if self.ai_provider() == "off":
            return Reply("Bunun için yapay zekayı açman gerekiyor (Ayarlar › Yapay zeka).", ok=False)
        m = re.search(r"^(.*?)\s*(?:dosya\w*|pdf\w*|belge\w*|rapor\w*|sunum\w*|tablo\w*|excel\w*|word\w*)?\s*"
                      r"(ozetle|ozetini cikar|ozetini soyle|tablo cikar|madde madde|ne anlatiyor|neler yaziyor|anlat)\b", f)
        what = m.group(2) if m else "ozetle"
        name_part = m.group(1) if m else ""
        kinds = ()
        for word, exts in FILE_TYPES.items():
            if re.search(r"\b" + word + r"\w*\b", f):
                kinds = exts
                break
        where = None
        for word, folder in FOLDERS.items():
            if re.search(r"\b" + word + r"\w*\b", name_part):
                where = folder
        stop = ("son", "en", "bu", "su", "bir", "dunku", "bugunku", "dosyayi", "dosyasini", "belgeyi", "belgesini",
                "pdfi", "pdf'i", "raporu")
        name = " ".join(w for w in name_part.split() if w not in stop and not w.startswith(("masaust", "indirilen", "belgeler")))
        if re.search(r"\b(dosya|belge|rapor|pdf)\w*\b", name_part):
            name = re.sub(r"\b(dosya|belge|rapor|pdf)\w*\b", "", name).strip() or name
        hit = self.dev.find_file(name=name, exts=kinds or (".pdf", ".docx", ".txt", ".md", ".pptx", ".xlsx", ".csv"),
                                 folder=where)
        if not hit:
            return Reply("Böyle bir belge bulamadım.", ok=False, kind="error")
        text = self.dev.read_text(hit["path"])
        if not text.strip():
            return Reply(f"{hit['name']} içindeki yazıyı okuyamadım.", ok=False, kind="error")
        task = {"tablo cikar": "Bu belgedeki önemli sayıları kısa bir liste halinde çıkar",
                "madde madde": "Bu belgeyi en fazla 5 kısa madde halinde özetle"}.get(what, "Bu belgeyi Türkçe, üç cümleyle özetle")
        out = self._ai_text(f"{task}. Belgenin adı: {hit['name']}.\n\n{text[:12000]}")
        if not out:
            return Reply("Yapay zekaya ulaşamadım.", ok=False, kind="error")
        return Reply(f"{hit['name']}: {out}", kind="info", data={"copy": out})

    def screen_ai(self, f, raw):
        if self.ai_provider() == "off":
            return Reply("Ekrana bakmam için yapay zekayı açman gerekiyor (Ayarlar › Yapay zeka).", ok=False)
        path = self.dev.screenshot()
        if not path:
            return Reply("Ekranı alamadım.", ok=False, kind="error")
        q = raw
        out = self._ai_text("Bu bilgisayar ekranının görüntüsüne bakarak şu soruyu Türkçe ve kısa cevapla: " + q, image=path)
        if not out:
            return Reply("Ekrana bakamadım. Seçili model resim görmüyor olabilir (Hafif model görmez; Dengeli ya da "
                         "Güçlü'yü seç).", ok=False, kind="error")
        return Reply(out, kind="info")

    def docs_ai(self, f, raw):
        index = getattr(self, "docs", None)
        if index is None or not index.files:
            return Reply("Henüz belge klasörü eklemedin. Yapay zeka sayfasından ekleyebilirsin.", ok=False)
        q = re.sub(r"(?i)^\s*(belgelerime sor|belgelerimde|belgelerime göre|dosyalarımda|dosyalarima|belgelerim)\s*[:,]?\s*", "", raw)
        hits = index.search(q, 4)
        if not hits:
            return Reply("Belgelerinde bununla ilgili bir şey bulamadım.", ok=False)
        if self.ai_provider() == "off":
            p, c, _s = hits[0]
            return Reply(f"{os.path.basename(p)} içinde: {c[:300]}", kind="info")
        ctx = "\n\n".join(f"[{os.path.basename(p)}]\n{c}" for p, c, _s in hits)
        out = self._ai_text("Aşağıdaki belge parçalarına dayanarak soruyu Türkçe ve kısa cevapla. Cevabın sonunda "
                            "hangi dosyadan aldığını söyle. Parçalarda yoksa 'belgelerinde bulamadım' de.\n\n"
                            f"{ctx}\n\nSoru: {q}")
        return Reply(out or "Yapay zekaya ulaşamadım.", ok=bool(out), kind="info")

    def ai_clipboard(self, f, raw):
        if self.ai_provider() == "off":
            return None
        intent = "ozetle" if "ozet" in f else "duzelt" if "duzelt" in f else "cevapla"
        return self.chat_ai(raw, intent)
