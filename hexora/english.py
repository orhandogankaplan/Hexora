"""Speaking to Hexora in English.

Hexora's brain understands Turkish. In English mode the common commands are turned into their Turkish
form here (fast, offline, exact); anything else goes through a free translator, and the answer comes
back translated to English.
"""

from __future__ import annotations

import re

NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
       "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "forty five": 45,
       "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "a hundred": 100, "hundred": 100}

UNIT = {"second": "saniye", "seconds": "saniye", "minute": "dakika", "minutes": "dakika", "hour": "saat", "hours": "saat"}

COLORS = {"red": "kırmızı", "blue": "mavi", "green": "yeşil", "yellow": "sarı", "orange": "turuncu", "purple": "mor",
          "pink": "pembe", "white": "beyaz", "warm": "sıcak", "cold": "soğuk", "cool": "soğuk"}

WHERE = {"downloads": "indirilenler", "documents": "belgeler", "desktop": "masaüstü", "pictures": "resimler",
         "music": "müzik", "videos": "videolar"}


def _digits(s: str) -> str:
    s = re.sub(r"\bhalf an hour\b", "30 minutes", s)
    s = re.sub(r"\ban? (second|minute|hour)\b", r"1 \1", s)
    s = re.sub(r"\b(" + "|".join(sorted(map(re.escape, NUM), key=len, reverse=True)) + r")\b",
               lambda m: str(NUM[m.group(1)]), s)
    return s


# (English pattern, Turkish template). Groups are put into {1}, {2}...
RULES: list[tuple[str, str]] = [
    (r"^(?:hey hexora,? )?what(?:'s| is) the time|^what time is it", "saat kaç"),
    (r"^what(?:'s| is) (?:the )?date(?: today)?|^what day is it", "bugün ayın kaçı"),
    (r"^good morning", "günaydın"),
    (r"^(?:what(?:'s| is) the )?weather(?: like)?(?: today)?$|^how(?:'s| is) the weather", "hava nasıl"),
    (r"^(?:what(?:'s| is) the )?weather (?:like )?tomorrow|^will it rain tomorrow", "yarın hava nasıl"),
    (r"^open (?:my |the )?(downloads|documents|desktop|pictures|music|videos)(?: folder)?$", "{1:where} klasörünü aç"),
    (r"^(?:open|launch|start|run) (.+)$", "{1} aç"),
    (r"^(?:close|quit|exit|kill) (?!the lights?)(.+)$", "{1} kapat"),
    (r"^(?:switch|go) to (.+)$", "{1} geç"),
    (r"^(?:turn|set) (?:the )?volume (?:to )?(\d+)(?: percent| %)?$", "sesi yüzde {1} yap"),
    (r"^(?:turn (?:the )?volume up|volume up|louder)$", "sesi aç"),
    (r"^(?:turn (?:the )?volume down|volume down|quieter)$", "sesi kıs"),
    (r"^(?:mute|be quiet)$", "sessize al"),
    (r"^(?:unmute)$", "sesi aç"),
    (r"^(?:set )?brightness (?:to )?(\d+)", "parlaklığı yüzde {1} yap"),
    (r"^play (.+?) by (.+)$", "{2} {1} çal"),
    (r"^play (.+)$", "{1} çal"),
    (r"^(?:pause|stop the music|stop music)$", "müziği durdur"),
    (r"^(?:resume|continue|play)$", "devam et"),
    (r"^(?:next|skip)(?: song| track)?$", "sonraki şarkı"),
    (r"^(?:previous|go back)(?: song| track)?$", "önceki şarkı"),
    (r"^what(?:'s| is) (?:this|the) song", "bu şarkı ne"),
    (r"^(?:set )?(?:a )?timer (?:for )?(\d+) (second|seconds|minute|minutes|hour|hours)", "{1} {2:u} zamanlayıcı kur"),
    (r"^(?:set )?(?:a )?(\d+) (second|seconds|minute|minutes|hour|hours) timer", "{1} {2:u} zamanlayıcı kur"),
    (r"^remind me (?:to )?(.+?) in (\d+) (minute|minutes|hour|hours)$", "{2} {3:u} sonra {1} hatırlat"),
    (r"^remind me (?:to )?(.+?) (?:at|tomorrow at) (\d{1,2})(?::(\d\d))?\s*(am|pm)?$", "{2:clock} {1} hatırlat"),
    (r"^take (?:a )?screenshot", "ekran görüntüsü al"),
    (r"^lock (?:the |my )?(?:computer|pc|screen)", "bilgisayarı kilitle"),
    (r"^(?:shut ?down|turn off) (?:the |my )?(?:computer|pc) in (\d+) (minute|minutes|hour|hours)",
     "{1} {2:u} sonra bilgisayarı kapat"),
    (r"^cancel (?:the )?shut ?down", "kapatmayı iptal et"),
    (r"^(?:what(?:'s| is) the )?battery", "pil kaç"),
    (r"^why is (?:my |the )?(?:computer|pc) slow", "bilgisayar neden yavaş"),
    (r"^(?:what(?:'s| is) my )?internet speed|^speed test", "internet hızım ne"),
    (r"^turn (on|off) (?:the )?wi-?fi|^wi-?fi (on|off)", "wi-fi'ı {1:onoff}"),
    (r"^turn (on|off) (?:the )?bluetooth", "bluetooth'u {1:onoff}"),
    (r"^turn (on|off) dark mode", "karanlık modu {1:onoff}"),
    (r"^turn (on|off) (?:the )?(.*?)\s*lights?$", "{2:room} ışıkları {1:onoff}"),
    (r"^turn (?:the )?(.*?)\s*lights? (on|off)$", "{1:room} ışıkları {2:onoff}"),
    (r"^(?:dim|set) (?:the )?(.*?)\s*lights? (?:to )?(\d+)(?: percent| %)?$", "{1:room} ışıkları yüzde {2} yap"),
    (r"^(?:make|turn) (?:the )?(.*?)\s*lights? (red|blue|green|yellow|orange|purple|pink|white|warm|cold|cool)$",
     "{1:room} ışıkları {2:color} yap"),
    (r"^(?:set )?(?:the )?(?:ac|air conditioner|thermostat) (?:to )?(\d+)(?: degrees)?$", "klimayı {1} derece yap"),
    (r"^(?:what(?:'s| is) on )?(?:my )?(?:calendar|schedule)(?: today)?$|^what do i have today", "bugün neyim var"),
    (r"^read (?:me )?(?:the )?news", "haberleri oku"),
    (r"^(?:read|what(?:'s| is) (?:in|on)) (?:the |my )?clipboard", "panoyu oku"),
    (r"^summari[sz]e (?:the |my )?clipboard", "panodakini özetle"),
    (r"^(?:type|write)[: ]+(.+)$", "yaz: {1}"),
    (r"^(?:take a note|note)[: ]+(.+)$", "not al: {1}"),
    (r"^read (?:me )?my notes", "notlarımı oku"),
    (r"^tell me a joke", "fıkra anlat"),
    (r"^(?:text|message|whatsapp) (\w+) (.+)$", "{1} {2} yaz"),
    (r"^(?:email|e-mail|mail) (\w+)[:,]? (.+)$", "{1} mail at: {2}"),
    (r"^(?:hello|hi|hey)$", "merhaba"),
    (r"^how are you", "nasılsın"),
    (r"^thank(?:s| you)", "teşekkürler"),
    (r"^what can you do", "neler yapabilirsin"),
    (r"^(?:stop|cancel|never ?mind)$", "boşver"),
    (r"^who (?:is|was) (.+)$", "{1} kimdir"),
    (r"^what (?:is|are) (?:a |an |the )?(.+)$", "{1} nedir"),
    (r"^(?:what(?:'s| is) on (?:the |my )?screen|look at (?:the |my )?screen)(.*)$", "ekranda ne var{1}"),
]


def _fill(tpl: str, groups: tuple) -> str:
    def rep(m):
        i = int(m.group(1))
        how = m.group(2)
        v = (groups[i - 1] if i - 1 < len(groups) else "") or ""
        if how == "u":
            return UNIT.get(v, v)
        if how == "onoff":
            return "aç" if v == "on" else "kapat"
        if how == "color":
            return COLORS.get(v, v)
        if how == "where":
            return WHERE.get(v, v)
        if how == "room":
            v = re.sub(r"\b(the|all|my)\b", "", v).strip()
            return {"living room": "salon", "bedroom": "yatak odası", "kitchen": "mutfak", "bathroom": "banyo",
                    "office": "çalışma odası", "kids room": "çocuk odası", "hall": "koridor"}.get(v, v)
        if how == "clock":
            h = int(v)
            mins = groups[i] if i < len(groups) and groups[i] else "00"
            ampm = groups[i + 1] if i + 1 < len(groups) else None
            if ampm == "pm" and h < 12:
                h += 12
            if ampm == "am" and h == 12:
                h = 0
            return f"saat {h}:{mins}'de"
        return v
    out = re.sub(r"\{(\d)(?::(\w+))?\}", rep, tpl)
    return re.sub(r"\s+", " ", out).strip()


def to_turkish(text: str, translate=None) -> str:
    """An English command in the form Hexora's brain understands."""
    t = text.strip().lower().rstrip(".!?")
    t = re.sub(r"^(?:hey )?hexora[, ]+", "", t)
    t = re.sub(r"^(?:please|can you|could you|would you)\s+", "", t)
    t = re.sub(r"\s+please$", "", t)
    t = _digits(t)
    for pat, tpl in RULES:
        m = re.search(pat, t)
        if m:
            groups = tuple(g for g in m.groups()) if m.groups() else ()
            if "wi-?fi" in pat or (pat.startswith("^turn (on|off) (?:the )?wi")):
                groups = (m.group(1) or m.group(2),)
            return _fill(tpl, groups)
    if translate:
        out = translate(text, "tr")
        if out:
            return out
    return text


def to_english(text: str, translate=None) -> str:
    if not text or not translate:
        return text
    return translate(text, "en") or text
