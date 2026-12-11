"""Hexora: the window, the floating orb, the tray icon, and the wiring between ears, brain, mouth and phone."""

from __future__ import annotations

import copy
import getpass
import json
import math
import os
import socket
import sys
import threading
import time

import numpy as np
from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QObject, QPoint, QPointF, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import (QColor, QConicalGradient, QGuiApplication, QLinearGradient, QPainter, QPainterPath, QPen,
                           QRadialGradient)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPlainTextEdit,
                               QScrollArea, QStackedLayout, QSystemTrayIcon, QVBoxLayout, QWidget)

from . import __version__, ears as E, english, i18n, triggers, ui, update, winapi
from . import widgets as W
from .brain import Brain, Reply
from .i18n import tt
from .mouth import Mouth, eleven_clone, eleven_voices, record, wav_bytes
from .server import PhoneServer, ensure_cert, local_ips
from .widgets import (Button, Card, Glyph, NavPane, PageStack, ProgressBar, QrView, Segmented, Toggle, app_icon,
                      app_icon_pixmap, c, label)

GITHUB = "https://github.com/orhandogankaplan/Hexora"

DEFAULTS = {
    "theme": "system",
    "wake": True, "wake_word": "hexora", "mic": "",
    "triggers": {"hotkey": {"on": True, "mods": ["ctrl", "alt"], "scan": 0x39}, "triple_esc": False},
    "voice_engine": "natural", "voice": "emel", "voice_rate": 0, "eleven_key": "", "eleven_voice": "",
    "eleven_voice_name": "", "beeps": True, "beep_volume": 0.6, "overlay": True, "overlay_pos": "bottom",
    "meter": "bars", "wake_sensitivity": "normal", "follow_up": True, "engine": "vosk",
    "port": 47392, "devices": {}, "close_to_tray": True, "tray_tip_shown": False, "welcomed": False,
    "lang": "tr", "auto_update": True, "last_update_check": 0.0, "skipped_version": "", "wizard_done": False,
    "home": {"hue_ip": "", "hue_key": "", "ha_url": "", "ha_token": ""},
    "brain": {"user_name": "", "city": "İstanbul", "timers": [], "notes": [], "persona": "normal", "events": [],
              "routines": [], "fixes": [], "ics_urls": [], "stats": {}, "daily": {}, "gemini_key": "",
              "gemini_model": "gemini-2.5-flash", "google_calendar_links": True, "last_brief": "",
              "ai": "local", "local_model": "", "contacts": [], "doc_folders": [],
              "custom": [{"say": "iş modu", "do": ["visual studio code aç", "spotify aç", "sesi yüzde 25 yap"],
                          "answer": "İş modu açık. Kolay gelsin!"},
                         {"say": "film modu", "do": ["parlaklığı yüzde 40 yap", "sesi yüzde 60 yap", "netflix aç"],
                          "answer": "Film modu hazır, iyi seyirler."}]},
    "history": [],
}

EXAMPLES = [
    ("Programlar ve pencereler", ["Spotify'ı aç", "Chrome'u kapat", "Discord'a geç", "Chrome'u sola yasla",
                                  "Pencereyi büyüt", "Spotify'ı aç ve sesi yüzde 30 yap"]),
    ("Müzik ve ses", ["Tarkan'dan Şımarık çal", "Şarkıyı geç", "Bu şarkı ne", "Sesi biraz kıs", "Biraz daha", "Sustur"]),
    ("Zaman ve takvim", ["Saat kaç", "10 dakikalık zamanlayıcı kur", "Yarın 9'da toplantıyı hatırlat",
                         "Yarın saat 3'te dişçi randevusu ekle", "Bugün neyim var", "Her sabah 9'da iş modunu aç"]),
    ("Bilgi", ["Günaydın", "Hava nasıl", "Dolar kaç", "Haberleri oku", "Galatasaray maçı kaç kaç", "Mimar Sinan kimdir"]),
    ("Çeviri ve hesap", ["Kapı İngilizce ne demek", "Thank you Türkçesi", "5 mil kaç kilometre", "100 fahrenhayt kaç derece",
                         "15 çarpı 23", "200'ün yüzde 18'i kaç"]),
    ("Dosyalar", ["İndirilenler klasörünü aç", "Dünkü PDF'i aç", "İndirilenlerdeki son dosyayı aç",
                  "Masaüstündeki rapor dosyasını aç"]),
    ("Bilgisayar", ["Pil kaç", "Bilgisayar neden yavaş", "İnternet hızım ne", "Wi-Fi'ı kapat", "Karanlık modu aç",
                    "Ekran görüntüsü al", "Bilgisayarı kilitle", "30 dakika sonra bilgisayarı kapat"]),
    ("Yazı", ["Yaz: yarın görüşürüz", "Not al: süt ve ekmek", "Notlarımı oku", "Panoyu oku", "Panodakini özetle"]),
    ("Sohbet", ["Merhaba", "Nasılsın", "Fıkra anlat", "Neler yapabilirsin"]),
]


def _clear(box):
    while box.count():
        it = box.takeAt(0)
        if it.widget():
            it.widget().deleteLater()
        elif it.layout():
            _clear(it.layout())


EXAMPLES_EN = [
    ("Programs and windows", ["Open Spotify", "Close Chrome", "Switch to Discord", "Open my downloads folder"]),
    ("Music and sound", ["Play Shape of You by Ed Sheeran", "Next song", "What is this song", "Set volume to 30", "Mute"]),
    ("Time and calendar", ["What time is it", "Set a timer for 10 minutes", "Remind me to call mom at 3 pm",
                           "What do I have today"]),
    ("Information", ["Good morning", "What's the weather like", "Read the news", "Who is Ada Lovelace"]),
    ("Smart home and messages", ["Turn off the living room lights", "Make the lights blue", "Set the AC to 22",
                                 "Text Mom I'm on my way"]),
    ("Computer", ["Battery", "Why is my computer slow", "Internet speed", "Turn off wifi", "Turn on dark mode",
                  "Take a screenshot", "Lock the computer", "Shut down the computer in 30 minutes"]),
    ("Writing and AI", ["Type: see you tomorrow", "Take a note: milk and bread", "Summarize the clipboard",
                        "What's on my screen"]),
    ("Chat", ["Hello", "How are you", "Tell me a joke", "What can you do"]),
]


class Settings:
    def __init__(self, folder: str | None = None):
        self.folder = folder or winapi.data_dir()
        os.makedirs(self.folder, exist_ok=True)
        self.path = os.path.join(self.folder, "settings.json")
        self.data = copy.deepcopy(DEFAULTS)
        self._lock = threading.Lock()
        try:
            with open(self.path, encoding="utf-8") as f:
                loaded = json.load(f)
            for k, v in loaded.items():
                if k in DEFAULTS and (type(v) is type(DEFAULTS[k]) or isinstance(DEFAULTS[k], (int, float))
                                      and isinstance(v, (int, float))):
                    if isinstance(v, dict) and k not in ("devices",):
                        self.data[k].update(v)
                    else:
                        self.data[k] = v
        except (OSError, ValueError):
            pass

    def __getitem__(self, k):
        return self.data[k]

    def __setitem__(self, k, v):
        self.data[k] = v
        self.save()

    def get(self, k, d=None):
        return self.data.get(k, d)

    def save(self):
        with self._lock:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)


# ====================================================================== the level meter (window and overlay)
class Meter(QWidget):
    """Hexora's one visual: a recorder-style strip of thin bars drawn from the real sound.

    sleep: a quiet row of short ticks   listen: your voice, scrolling in, in the accent colour
    think: a soft highlight running along the ticks   talk: Hexora's own voice   off: dimmed ticks
    """
    clicked = Signal()

    def __init__(self, app: "Hexora", bars: int = 28, w: int = 220, h: int = 44, parent=None):
        super().__init__(parent)
        self.app = app
        self.n = bars
        self.setFixedSize(w, h)
        self.mode = "sleep"
        self.hist = [0.0] * bars
        self.t0 = time.time()
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Dinlemek için tıkla")
        self._t = W.timer(self, 33, self._tick)
        self._t.start()

    def _tick(self):
        lv = 0.0
        if self.mode == "listen":
            lv = min(1.0, self.app.ears.level * 12)
        elif self.mode == "talk":
            lv = min(1.0, self.app.mouth.level * 2.4)
        self.hist = self.hist[1:] + [lv]
        if self.isVisible():
            self.update()

    def mousePressEvent(self, e):
        self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        gap = w / self.n
        bw = max(2.0, gap * 0.38)
        mid = h / 2
        t = time.time() - self.t0
        on = QColor(c("accent"))
        idle = QColor(c("text3"))
        style = self.app.settings.get("meter", "bars")
        for i in range(self.n):
            x = i * gap + (gap - bw) / 2
            v = self.hist[i]
            col = QColor(idle)
            hh = 3.0
            if self.mode in ("listen", "talk"):
                hh = 3 + (h - 6) * v
                col = QColor(on if self.mode == "listen" else c("text"))
                col.setAlphaF(0.35 + 0.65 * (i / self.n))
            elif self.mode == "think":
                k = math.exp(-((i - (t * 22) % (self.n + 8) + 4) ** 2) / 6)
                hh = 3 + 8 * k
                col = QColor(on)
                col.setAlphaF(0.25 + 0.75 * k)
            elif self.mode == "off":
                col.setAlphaF(0.35)
            if style == "dots":
                r = max(1.5, min(bw, hh) / 2 + 1)
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawEllipse(QPointF(x + bw / 2, mid), r, r)
                continue
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            if style == "wave":
                p.drawRoundedRect(QRectF(x, h - 4 - hh, bw, hh), bw / 2, bw / 2)
            else:
                p.drawRoundedRect(QRectF(x, mid - hh / 2, bw, hh), bw / 2, bw / 2)
        p.end()


class Overlay(QWidget):
    """A small flyout (like Windows' own) while Hexora listens or answers. Follows the light/dark theme."""

    def __init__(self, app: "Hexora"):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.app = app
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 12, 20, 12)
        lay.setSpacing(16)
        self.meter = Meter(app, bars=14, w=78, h=34)
        self.meter.clicked.connect(app.listen)
        lay.addWidget(self.meter, 0, Qt.AlignVCenter)
        col = QVBoxLayout()
        col.setSpacing(1)
        self.top = QLabel("")
        self.top.setFont(W.font(12))
        self.text = QLabel("")
        self.text.setFont(W.font(15, 600))
        self.text.setWordWrap(True)
        self.text.setMaximumWidth(520)
        col.addStretch(1)
        col.addWidget(self.top)
        col.addWidget(self.text)
        col.addStretch(1)
        lay.addLayout(col, 1)
        self._k = 0.0
        self._a = W.va(self, 180)
        self._a.valueChanged.connect(self._set_k)
        self._hide = W.timer(self, 4500, self.fade_out, True)

    @property
    def orb(self):  # older name, kept for callers
        return self.meter

    def _set_k(self, v):
        self._k = float(v)
        self.setWindowOpacity(self._k)
        if self._k <= 0.001 and self._a.endValue() == 0.0:
            self.hide()

    def show_state(self, mode: str, top: str, text: str, linger: int = 0):
        top, text = tt(top), tt(text)
        if not self.app.settings["overlay"]:
            return
        self.meter.mode = mode
        self.top.setText(top)
        self.top.setStyleSheet(f"color: {W.P['text2']};")
        self.text.setStyleSheet(f"color: {W.P['text']};")
        self.text.setText(text)
        self.text.setMinimumWidth(min(self.text.fontMetrics().horizontalAdvance(text) + 8, 520))
        self.adjustSize()
        w = max(340, min(660, self.sizeHint().width()))
        h = max(70, self.sizeHint().height())
        scr = QGuiApplication.primaryScreen().availableGeometry()
        pos = self.app.settings.get("overlay_pos", "bottom")
        x = {"bottom": scr.center().x() - w // 2, "top": scr.center().x() - w // 2,
             "right": scr.right() - w - 24}.get(pos, scr.center().x() - w // 2)
        y = {"top": scr.top() + 24}.get(pos, scr.bottom() - h - 24)
        self.setGeometry(x, y, w, h)
        if not self.isVisible() or self._a.endValue() == 0.0:
            self.show()
            self._a.stop(); self._a.setStartValue(self._k); self._a.setEndValue(1.0); self._a.start()
        if linger:
            self._hide.start(linger)
        else:
            self._hide.stop()

    def fade_out(self):
        self._a.stop(); self._a.setStartValue(self._k); self._a.setEndValue(0.0); self._a.start()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(c("stroke2"), 1))
        p.setBrush(c("card2") if W.DARK_MODE else QColor("#fbfbfb"))
        p.drawRoundedRect(r, 8, 8)
        p.end()


# ====================================================================== page pieces
class Page(QScrollArea):
    def __init__(self, title: str, subtitle: str = ""):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("pageInner")
        self.setWidget(inner)
        self.viewport().setAutoFillBackground(False)
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(36, 26, 36, 36)
        self.body.setSpacing(8)
        self.body.addWidget(label(title, 28, 600, display=True))
        if subtitle:
            self.body.addWidget(label(subtitle, 14, 400, "text2", wrap=True))
        self.body.addSpacing(14)

    def section(self, text: str):
        lb = label(text, 14, 600)
        lb.setContentsMargins(2, 18, 0, 4)
        self.body.addWidget(lb)

    def finish(self):
        self.body.addStretch(1)


class SettingRow(Card):
    def __init__(self, glyph: str, title: str, desc: str, control: QWidget | None = None, parent=None):
        super().__init__(parent, radius=6)
        self.setMinimumHeight(68)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 10, 16, 10)
        lay.setSpacing(16)
        lay.addWidget(Glyph(glyph, 18))
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(label(title, 14))
        self.desc = label(desc, 12, 400, "text2", wrap=True) if desc else None
        if self.desc:
            col.addWidget(self.desc)
        lay.addLayout(col, 1)
        self.controls = QHBoxLayout()
        self.controls.setSpacing(12)
        if control is not None:
            self.controls.addWidget(control, 0, Qt.AlignVCenter)
        lay.addLayout(self.controls)


class Entry(QWidget):
    """One exchange in the log: the time, what you said, and what Hexora answered or did."""

    def __init__(self, when: str, said: str, answer: str, ok: bool = True, source: str = "", parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 10, 0, 10)
        lay.setSpacing(16)
        t = label(when, 12, 400, "text3")
        t.setFixedWidth(42)
        t.setAlignment(Qt.AlignRight | Qt.AlignTop)
        lay.addWidget(t, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(3)
        top = QHBoxLayout()
        top.setSpacing(8)
        s1 = label(said, 14, 600, wrap=True)
        s1.setTextInteractionFlags(Qt.TextSelectableByMouse)
        top.addWidget(s1, 1)
        if source:
            top.addWidget(label(source, 11, 400, "text3"), 0, Qt.AlignTop)
        col.addLayout(top)
        a = label(answer, 14, 400, "text2" if ok else "red", wrap=True)
        a.setTextInteractionFlags(Qt.TextSelectableByMouse)
        col.addWidget(a)
        lay.addLayout(col, 1)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setPen(QPen(c("stroke"), 1))
        p.drawLine(58, self.height() - 1, self.width(), self.height() - 1)
        p.end()


E_DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


class WeekChart(QWidget):
    """Seven plain columns with their numbers: no gradients, one colour."""

    def __init__(self, data: list[tuple[str, int]], parent=None):
        super().__init__(parent)
        self.data = data
        self.setFixedHeight(150)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = len(self.data)
        w, h = self.width(), self.height()
        mx = max([v for _, v in self.data] or [1]) or 1
        slot = w / n
        bw = min(36.0, slot * 0.5)
        base = h - 22
        p.setPen(QPen(c("stroke2"), 1))
        p.drawLine(0, int(base) + 1, w, int(base) + 1)
        for i, (name, v) in enumerate(self.data):
            x = i * slot + (slot - bw) / 2
            bh = (base - 22) * v / mx
            p.setPen(Qt.NoPen)
            p.setBrush(c("accent") if i == n - 1 else c("text3"))
            if bh > 0:
                p.drawRoundedRect(QRectF(x, base - bh, bw, bh), 3, 3)
            p.setPen(c("text2"))
            p.setFont(W.font(11))
            p.drawText(QRectF(i * slot, base + 4, slot, 18), W.kv(Qt.AlignCenter), name)
            if v:
                p.drawText(QRectF(i * slot, base - bh - 18, slot, 16), W.kv(Qt.AlignCenter), str(v))
        p.end()


class StatRow(QWidget):
    def __init__(self, name: str, n: int, share: float, parent=None):
        super().__init__(parent)
        self.name, self.n, self.share = name, n, share
        self.setFixedHeight(30)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(c("text"))
        p.setFont(W.font(13))
        p.drawText(QRectF(0, 0, 200, self.height()), W.kv(Qt.AlignVCenter | Qt.AlignLeft), self.name)
        x0, x1 = 210, self.width() - 60
        p.setPen(Qt.NoPen)
        p.setBrush(c("subtle2"))
        p.drawRoundedRect(QRectF(x0, 12, x1 - x0, 6), 3, 3)
        p.setBrush(c("accent"))
        p.drawRoundedRect(QRectF(x0, 12, max(6, (x1 - x0) * self.share), 6), 3, 3)
        p.setPen(c("text2"))
        p.drawText(QRectF(x1 + 10, 0, 50, self.height()), W.kv(Qt.AlignVCenter | Qt.AlignLeft), str(self.n))
        p.end()


# ====================================================================== main window
class MainWindow(QWidget):
    def __init__(self, app: "Hexora"):
        super().__init__()
        self.app = app
        self.setWindowTitle("Hexora")
        self.setWindowIcon(app.icon)
        self.resize(1140, 800)
        self.setMinimumSize(940, 640)
        self.build()

    def build(self):
        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)
        self.setStyleSheet(self.app.stylesheet())
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.nav = NavPane([("home", "chat", "Konuşma"), ("can", "list", "Neler yapabilir"),
                            ("custom", "bolt", "Komutlar ve rutinler"), ("calendar", "calendar", "Takvim"),
                            ("fixes", "edit", "Düzeltmeler"), ("stats", "chart", "İstatistik"),
                            ("ai", "bolt", "Yapay zeka"), ("smart", "bulb", "Akıllı ev ve kişiler"),
                            ("phone", "phone", "Telefon"), ("voice", "mic", "Ses ve dinleme"),
                            ("settings", "settings", "Ayarlar")])
        brand = QHBoxLayout()
        brand.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(app_icon_pixmap(64).scaled(26, 26, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        logo.setFixedSize(26, 26)
        brand.addWidget(logo)
        brand.addWidget(label("Hexora", 15, 600, display=True), 1)
        self.nav.header.addLayout(brand)
        quit_btn = Button("Hexora'yı kapat", "subtle", "power", height=36)
        quit_btn.clicked.connect(self.app.quit_app)
        self.nav.layout().addSpacing(4)
        self.nav.layout().addWidget(quit_btn, 0, Qt.AlignLeft)
        root.addWidget(self.nav)
        self.stack = PageStack()
        root.addWidget(self.stack, 1)
        for key, fn in (("home", self.build_home), ("can", self.build_can), ("custom", self.build_custom),
                        ("calendar", self.build_calendar), ("fixes", self.build_fixes), ("stats", self.build_stats),
                        ("ai", self.build_ai), ("smart", self.build_smart),
                        ("phone", self.build_phone), ("voice", self.build_voice), ("settings", self.build_settings)):
            self.stack.add(key, fn())
        self.nav.selected.connect(self.go)
        self.nav.select("home", emit=False)
        self.stack.current = None
        self.stack.show_page("home")
        self.refresh_state()
        self.refresh_history()
        self.refresh_phone()
        self.refresh_ai()

    def go(self, key: str):
        self.nav.select(key, emit=False)
        self.stack.show_page(key)
        if key == "stats":
            self.refresh_stats()
        elif key == "ai":
            self.refresh_ai()
        elif key == "calendar":
            self.refresh_calendar()
        elif key == "smart":
            self.refresh_smart()

    # -------------------------------------------------------------- home (the log)
    def build_home(self) -> QWidget:
        page = QWidget()
        page.setObjectName("pageInner")
        v = QVBoxLayout(page)
        v.setContentsMargins(36, 26, 36, 20)
        v.setSpacing(12)
        band = Card(radius=8)
        bl = QHBoxLayout(band)
        bl.setContentsMargins(22, 16, 18, 16)
        bl.setSpacing(18)
        tc = QVBoxLayout()
        tc.setSpacing(2)
        self.state_title = label("", 20, 600, display=True)
        self.state_text = label("", 13, 400, "text2", wrap=True)
        tc.addWidget(self.state_title)
        tc.addWidget(self.state_text)
        self.model_box = QWidget()
        mb = QHBoxLayout(self.model_box)
        mb.setContentsMargins(0, 8, 0, 0)
        mb.setSpacing(12)
        self.model_btn = Button("Türkçe ses modelini indir · 35 MB", "accent", "download")
        self.model_btn.clicked.connect(self.app.download_model)
        mb.addWidget(self.model_btn)
        self.model_bar = ProgressBar()
        self.model_bar.setFixedWidth(220)
        self.model_bar.hide()
        mb.addWidget(self.model_bar)
        mb.addStretch(1)
        tc.addWidget(self.model_box)
        bl.addLayout(tc, 1)
        self.meter = Meter(self.app)
        self.meter.clicked.connect(self.app.listen)
        bl.addWidget(self.meter, 0, Qt.AlignVCenter)
        mic = Button("Dinle", "accent", "mic", height=36)
        mic.clicked.connect(self.app.listen)
        bl.addWidget(mic, 0, Qt.AlignVCenter)
        v.addWidget(band)
        self.ai_offer = Card(radius=8)
        ol = QHBoxLayout(self.ai_offer)
        ol.setContentsMargins(22, 12, 14, 12)
        ol.setSpacing(14)
        oc = QVBoxLayout()
        oc.setSpacing(1)
        oc.addWidget(label("Sohbet yeteneği ekle", 14, 600))
        oc.addWidget(label("Hexora'nın bilmediği sorulara da cevap versin. Ücretsiz, bu bilgisayarda çalışır, hesap ya da "
                           "anahtar gerekmez.", 12, 400, "text2", wrap=True))
        ol.addLayout(oc, 1)
        ob = Button("Kur", "standard", "download")
        ob.clicked.connect(lambda: (self.go("ai"), self.app.setup_ai()))
        ol.addWidget(ob, 0, Qt.AlignVCenter)
        later = Button("", "subtle", "dismiss", height=32)
        later.setFixedWidth(34)
        later.setToolTip("Gizle")
        later.clicked.connect(lambda: (self.app.set_brain("ai_offer_hidden", True), self.ai_offer.hide()))
        ol.addWidget(later, 0, Qt.AlignVCenter)
        v.addWidget(self.ai_offer)

        head = QHBoxLayout()
        head.addWidget(label("Bugün", 14, 600))
        head.addStretch(1)
        clear = Button("Temizle", "subtle", "delete", height=28)
        clear.clicked.connect(self.app.clear_history)
        head.addWidget(clear)
        v.addSpacing(6)
        v.addLayout(head)

        self.chat_area = QScrollArea()
        self.chat_area.setWidgetResizable(True)
        self.chat_area.setFrameShape(QFrame.NoFrame)
        self.chat_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("pageInner")
        self.chat = QVBoxLayout(inner)
        self.chat.setContentsMargins(0, 0, 10, 0)
        self.chat.setSpacing(0)
        self.chat.addStretch(1)
        self.chat_area.setWidget(inner)
        self.chat_area.viewport().setAutoFillBackground(False)
        v.addWidget(self.chat_area, 1)

        bar = Card(radius=6)
        bar.setFixedHeight(46)
        bl2 = QHBoxLayout(bar)
        bl2.setContentsMargins(14, 4, 6, 4)
        self.input = QLineEdit()
        self.input.setPlaceholderText(tt("Yazarak da söyleyebilirsin — örneğin: Spotify'ı aç ve sesi yüzde 30 yap"))
        self.input.setFont(W.font(14))
        self.input.setStyleSheet(f"QLineEdit {{ background: transparent; border: 0; color: {W.P['text']}; }}")
        self.input.returnPressed.connect(self._send)
        bl2.addWidget(self.input, 1)
        send = Button("Gönder", "standard", "send", height=34)
        send.clicked.connect(self._send)
        bl2.addWidget(send)
        v.addWidget(bar)
        return page

    def _send(self):
        t = self.input.text().strip()
        if t:
            self.input.clear()
            self.app.handle(t, "pc-typed")

    def refresh_state(self):
        a = self.app
        st = a.ears.state
        mode = {"listen": "listen", "busy": "talk" if a.mouth.speaking else "think"}.get(st, "sleep")
        hk = ui.combo_text(a.settings["triggers"]["hotkey"])
        ww = a.settings["wake_word"].capitalize()
        ready = E.model_ready(a.folder) or bool(a.shots)
        if a.shots and self.meter.mode == "listen":
            st = "listen"
        self.model_box.setVisible(not ready)
        if not ready:
            self.state_title.setText(tt("Ses modeli gerekiyor"))
            self.state_text.setText(tt("Konuşmanı anlamak için Türkçe modeli bir kez indirmem gerek. Model bu bilgisayarda "
                                    "çalışır; sesin hiçbir yere gönderilmez. O zamana kadar yazarak kullanabilirsin."))
            mode = "off"
        elif st == "listen":
            self.state_title.setText(tt("Dinliyorum"))
            self.state_text.setText(tt("Konuşmayı bitirdiğinde kendiliğinden anlar."))
        elif st == "busy":
            self.state_title.setText(tt("Konuşuyor" if a.mouth.speaking else "Düşünüyor"))
            self.state_text.setText(tt(""))
        elif st == "off":
            self.state_title.setText(tt("Mikrofon kapalı"))
            self.state_text.setText(tt("Mikrofon açılamadı: ") + f"{a.ears.error[:90]}" if a.ears.error else tt("Yazarak kullanabilirsin."))
            mode = "off"
        else:
            self.state_title.setText(tt("Hazır"))
            ways = []
            en = a.lang == "en"
            if a.settings["wake"]:
                ways.append(f"say “Hey {ww}”" if en else f"“Hey {ww}” de")
            if a.settings["triggers"]["hotkey"].get("on", True):
                ways.append(f"press {hk}" if en else f"{hk} tuşlarına bas")
            if en:
                self.state_text.setText((" or ".join(ways) or "Click Listen").capitalize() + ", then talk.")
            else:
                self.state_text.setText((" ya da ".join(ways) or "Dinle'ye tıkla") + ", sonra konuş.")
        self.meter.mode = mode

    def refresh_history(self):
        while self.chat.count() > 1:
            it = self.chat.takeAt(1)
            if it.widget():
                it.widget().deleteLater()
        hist = self.app.settings["history"][-60:]
        pairs = []
        i = 0
        while i < len(hist):
            h = hist[i]
            if h["who"] == "me" and i + 1 < len(hist) and hist[i + 1]["who"] == "hexora":
                pairs.append((h, hist[i + 1]))
                i += 2
            else:
                i += 1
        if not pairs:
            self.chat.addWidget(label("Söylediklerin ve Hexora'nın yaptıkları burada listelenir.", 13, 400, "text3"))
        for me, tu in pairs[-30:]:
            when = time.strftime("%H:%M", time.localtime(me.get("t", time.time())))
            src = tt({"phone": "telefondan", "phone-pc": "telefondan", "pc-typed": "yazıyla"}.get(me.get("src", ""), ""))
            self.chat.addWidget(Entry(when, me["text"], tu["text"], not tu.get("err"), src))
        QTimer.singleShot(30, lambda: self.chat_area.verticalScrollBar().setValue(
            self.chat_area.verticalScrollBar().maximum()))

    # -------------------------------------------------------------- what Hexora can do
    def build_can(self) -> Page:
        pg = Page("Neler yapabilir", "Birine tıkla, hemen dene. Aynısını söyleyebilir ya da yazabilirsin.")
        for title, items in (EXAMPLES_EN if self.app.lang == "en" else EXAMPLES):
            pg.section(title)
            row = ui.FlowBox()
            for t in items:
                b = Button(t, "standard", height=34)
                b.clicked.connect(lambda _=False, t=t: (self.go("home"), self.app.handle(t, "pc-typed")))
                row.add(b)
            pg.body.addWidget(row)
        pg.finish()
        return pg

    # -------------------------------------------------------------- custom commands
    def build_custom(self) -> Page:
        pg = Page("Komutlar ve rutinler", "Tek cümleyle birkaç iş yaptır ya da bir işi her gün aynı saatte kendiliğinden yaptır.")
        pg.section("Komutlarım")
        pg.body.addWidget(label("Her adım, Hexora'ya söyleyebileceğin bir cümle ya da bir web adresi.", 12, 400, "text2"))
        self.custom_box = QVBoxLayout()
        self.custom_box.setSpacing(6)
        pg.body.addLayout(self.custom_box)
        add = Button("Yeni komut", "standard", "add")
        add.clicked.connect(lambda: self.edit_custom(None))
        pg.body.addSpacing(4)
        pg.body.addWidget(add, 0, Qt.AlignLeft)
        self.custom_editor = Card(radius=6)
        self.custom_editor.hide()
        ed = QVBoxLayout(self.custom_editor)
        ed.setContentsMargins(18, 16, 18, 16)
        ed.setSpacing(8)
        ed.addWidget(label("Söyleyince", 13, 600))
        self.ed_say = self._line("Örneğin: oyun modu")
        ed.addWidget(self.ed_say)
        ed.addWidget(label("Yapılacaklar (her satıra bir tane)", 13, 600))
        self.ed_do = QPlainTextEdit()
        self.ed_do.setPlaceholderText("discord aç\nsteam aç\nsesi yüzde 70 yap")
        self.ed_do.setFixedHeight(110)
        self.ed_do.setFont(W.font(14))
        self.ed_do.setStyleSheet(self._field_css("QPlainTextEdit"))
        ed.addWidget(self.ed_do)
        ed.addWidget(label("Cevap (isteğe bağlı)", 13, 600))
        self.ed_answer = self._line("Örneğin: Oyun modu açık, iyi eğlenceler!")
        ed.addWidget(self.ed_answer)
        br = QHBoxLayout()
        save = Button("Kaydet", "accent", "check")
        save.clicked.connect(self.save_custom)
        cancel = Button("Vazgeç", "standard")
        cancel.clicked.connect(lambda: self.custom_editor.hide())
        br.addWidget(save)
        br.addWidget(cancel)
        br.addStretch(1)
        ed.addLayout(br)
        pg.body.addWidget(self.custom_editor)
        self._editing = None
        pg.section("Rutinler")
        pg.body.addWidget(label("Söyleyerek ekle: “Her sabah 9'da iş modunu aç”, “Hafta içi her gün akşam 7'de bilgisayarı kilitle”.",
                                12, 400, "text2", wrap=True))
        self.routine_box = QVBoxLayout()
        self.routine_box.setSpacing(6)
        pg.body.addLayout(self.routine_box)
        self.refresh_custom()
        pg.finish()
        return pg

    def _field_css(self, cls="QLineEdit") -> str:
        P = W.P
        return (f"{cls} {{ background: {P['card2']}; border: 1px solid {P['stroke2']}; border-bottom: 2px solid "
                f"{P['text3']}; border-radius: 6px; padding: 6px 10px; color: {P['text']}; }} {cls}:focus {{ "
                f"border-bottom: 2px solid {P['accent']}; }}")

    def _line(self, placeholder: str, password: bool = False) -> QLineEdit:
        e = QLineEdit()
        e.setPlaceholderText(tt(placeholder))
        e.setFont(W.font(14))
        e.setFixedHeight(36)
        e.setStyleSheet(self._field_css())
        if password:
            e.setEchoMode(QLineEdit.Password)
        return e

    def refresh_custom(self):
        while self.custom_box.count():
            it = self.custom_box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        cmds = self.app.settings["brain"].get("custom", [])
        if not cmds:
            self.custom_box.addWidget(label("Henüz komutun yok.", 13, 400, "text3"))
        for i, cmd in enumerate(cmds):
            row = SettingRow("bolt", f"“{cmd['say']}”", " → ".join(cmd.get("do", [])) or "—")
            run = Button("Dene", "standard", "play", height=30)
            run.clicked.connect(lambda _=False, s=cmd["say"]: (self.go("home"), self.app.handle(s, "pc-typed")))
            ed = Button("", "subtle", "edit", height=30)
            ed.setFixedWidth(34)
            ed.clicked.connect(lambda _=False, i=i: self.edit_custom(i))
            rm = Button("", "subtle", "delete", height=30)
            rm.setFixedWidth(34)
            rm.clicked.connect(lambda _=False, i=i: QTimer.singleShot(0, lambda: self.app.remove_custom(i)))
            for b in (run, ed, rm):
                row.controls.addWidget(b)
            self.custom_box.addWidget(row)
        while self.routine_box.count():
            it = self.routine_box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        rs = self.app.settings["brain"].get("routines", [])
        if not rs:
            self.routine_box.addWidget(label("Henüz rutinin yok.", 13, 400, "text3"))
        for i, r in enumerate(rs):
            row = SettingRow("history", f"{r['when_say']} {r['time']}", f"“{r['say']}”")
            rm = Button("", "subtle", "delete", height=30)
            rm.setFixedWidth(34)
            rm.clicked.connect(lambda _=False, i=i: QTimer.singleShot(0, lambda: self.app.remove_routine(i)))
            row.controls.addWidget(rm)
            self.routine_box.addWidget(row)

    def edit_custom(self, i):
        self._editing = i
        cmd = self.app.settings["brain"]["custom"][i] if i is not None else {"say": "", "do": [], "answer": ""}
        self.ed_say.setText(cmd["say"])
        self.ed_do.setPlainText("\n".join(cmd.get("do", [])))
        self.ed_answer.setText(cmd.get("answer", ""))
        self.custom_editor.show()
        self.ed_say.setFocus()

    def save_custom(self):
        say = self.ed_say.text().strip()
        steps = [s.strip() for s in self.ed_do.toPlainText().splitlines() if s.strip()]
        if not say or not steps:
            self.toast("Bir cümle ve en az bir adım yaz.", "warning", "red")
            return
        self.app.save_custom(self._editing, {"say": say, "do": steps, "answer": self.ed_answer.text().strip()})
        self.custom_editor.hide()

    # -------------------------------------------------------------- calendar
    def build_calendar(self) -> Page:
        b = self.app.settings["brain"]
        pg = Page("Takvim", "“Yarın saat 3'te dişçi randevusu ekle” de; “Bugün neyim var” diye sor.")
        self.cal_box = QVBoxLayout()
        self.cal_box.setSpacing(6)
        pg.body.addLayout(self.cal_box)
        pg.section("Takvim bağlantıları")
        pg.body.addWidget(label("Google Takvim'de: Ayarlar › takvimin › “iCal biçimindeki gizli adres”. Outlook'ta: "
                                "Takvimi yayımla › ICS bağlantısı. Bu adresi buraya yapıştırınca Hexora etkinliklerini okur "
                                "(sadece okur, değiştiremez).", 12, 400, "text2", wrap=True))
        row = QHBoxLayout()
        self.ics_in = self._line("https://calendar.google.com/calendar/ical/…/basic.ics")
        row.addWidget(self.ics_in, 1)
        addb = Button("Ekle", "standard", "add")
        addb.clicked.connect(lambda: self.app.add_ics(self.ics_in.text().strip()))
        row.addWidget(addb)
        pg.body.addLayout(row)
        self.ics_box = QVBoxLayout()
        pg.body.addLayout(self.ics_box)
        gl = Toggle(b.get("google_calendar_links", True))
        gl.toggled.connect(lambda on: self.app.set_brain("google_calendar_links", on))
        pg.body.addWidget(SettingRow("calendar", "Google Takvim'e de ekle",
                                     "Yeni etkinlikte Google Takvim, bilgileri doldurulmuş olarak açılır; Kaydet'e basman yeter.", gl))
        pg.finish()
        return pg

    def refresh_calendar(self):
        for box in (self.cal_box, self.ics_box):
            while box.count():
                it = box.takeAt(0)
                if it.widget():
                    it.widget().deleteLater()
        import datetime as dt
        today = dt.date.today()
        any_ = False
        for k in range(7):
            day = today + dt.timedelta(days=k)
            try:
                items = self.app.brain.day_events(day)
            except Exception:
                items = []
            if not items:
                continue
            any_ = True
            name = "Bugün" if k == 0 else "Yarın" if k == 1 else f"{day.day:02d}.{day.month:02d} {E_DAYS[day.weekday()]}"
            self.cal_box.addWidget(label(name, 13, 600, "text2"))
            for e in items:
                self.cal_box.addWidget(SettingRow("calendar", e["title"], e["time"] or "Tüm gün"))
        if not any_:
            self.cal_box.addWidget(label("Önümüzdeki 7 günde bir şey yok.", 13, 400, "text3"))
        for i, url in enumerate(self.app.settings["brain"].get("ics_urls", [])):
            row = SettingRow("link", "Bağlı takvim", url[:70] + ("…" if len(url) > 70 else ""))
            rm = Button("Kaldır", "subtle", height=28)
            rm.clicked.connect(lambda _=False, i=i: QTimer.singleShot(0, lambda: self.app.remove_ics(i)))
            row.controls.addWidget(rm)
            self.ics_box.addWidget(row)

    # -------------------------------------------------------------- corrections
    def build_fixes(self) -> Page:
        pg = Page("Düzeltmeler", "Hexora bir kelimeyi hep yanlış duyuyorsa, doğrusunu bir kez öğret.")
        card = Card(radius=6)
        cl = QHBoxLayout(card)
        cl.setContentsMargins(16, 12, 16, 12)
        cl.setSpacing(10)
        self.fix_heard = self._line("Duyduğu: kuzu muzu")
        self.fix_meant = self._line("Doğrusu: kuzu kuzu")
        cl.addWidget(self.fix_heard, 1)
        cl.addWidget(label("→", 16, 400, "text2"))
        cl.addWidget(self.fix_meant, 1)
        addb = Button("Öğret", "accent", "check")
        addb.clicked.connect(lambda: self.app.add_fix(self.fix_heard.text(), self.fix_meant.text()))
        cl.addWidget(addb)
        pg.body.addWidget(card)
        pg.body.addWidget(label("İpucu: Konuşma sayfasında yanlış anlaşılan bir cümleyi kopyalayıp buraya yapıştırabilirsin.",
                                12, 400, "text3", wrap=True))
        self.fix_box = QVBoxLayout()
        self.fix_box.setSpacing(6)
        pg.body.addSpacing(8)
        pg.body.addLayout(self.fix_box)
        self.refresh_fixes()
        pg.finish()
        return pg

    def refresh_fixes(self):
        while self.fix_box.count():
            it = self.fix_box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        fixes = self.app.settings["brain"].get("fixes", [])
        if not fixes:
            self.fix_box.addWidget(label("Henüz düzeltme yok.", 13, 400, "text3"))
        for i, fx in enumerate(fixes):
            row = SettingRow("edit", f"“{fx['heard']}”  →  “{fx['meant']}”", "")
            rm = Button("", "subtle", "delete", height=30)
            rm.setFixedWidth(34)
            rm.clicked.connect(lambda _=False, i=i: QTimer.singleShot(0, lambda: self.app.remove_fix(i)))
            row.controls.addWidget(rm)
            self.fix_box.addWidget(row)

    # -------------------------------------------------------------- statistics
    def build_stats(self) -> Page:
        pg = Page("İstatistik", "Hexora'yı nasıl kullandığın; sadece bu bilgisayarda tutulur.")
        self.stats_box = QVBoxLayout()
        self.stats_box.setSpacing(10)
        pg.body.addLayout(self.stats_box)
        pg.finish()
        return pg

    def refresh_stats(self):
        while self.stats_box.count():
            it = self.stats_box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        b = self.app.settings["brain"]
        st = b.get("stats", {})
        daily = b.get("daily", {})
        import datetime as dt
        days = [(dt.date.today() - dt.timedelta(days=k)) for k in range(6, -1, -1)]
        week = [daily.get(d.isoformat(), 0) for d in days]
        tiles = QHBoxLayout()
        tiles.setSpacing(10)
        for num, cap in ((sum(st.values()), "toplam komut"), (sum(week), "son 7 gün"),
                         (daily.get(dt.date.today().isoformat(), 0), "bugün")):
            card = Card(radius=6)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(18, 14, 18, 14)
            cl.addWidget(label(f"{num:,}".replace(",", "."), 26, 600, display=True))
            cl.addWidget(label(cap, 12, 400, "text2"))
            tiles.addWidget(card)
        self.stats_box.addLayout(tiles)
        short = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
        chart = WeekChart([(short[d.weekday()], n) for d, n in zip(days, week)])
        card = Card(radius=6)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 14, 18, 14)
        cl.addWidget(label("Günlük komut sayısı", 13, 600))
        cl.addWidget(chart)
        self.stats_box.addWidget(card)
        self.stats_box.addWidget(label("En çok kullandıkların", 14, 600))
        names = {"open_app": "Program açma", "close_app": "Program kapatma", "volume": "Ses", "media": "Müzik",
                 "clock": "Saat ve tarih", "weather": "Hava durumu", "currency": "Döviz", "reminder": "Hatırlatıcı",
                 "timer": "Zamanlayıcı", "search": "Arama", "calc": "Hesap", "wiki": "Vikipedi", "note": "Not",
                 "greet": "Sohbet", "joke": "Fıkra", "custom": "Kendi komutların", "screenshot": "Ekran görüntüsü",
                 "translate": "Çeviri", "units": "Birim çevirme", "news": "Haberler", "scores": "Maç sonuçları",
                 "play_music": "Şarkı çalma", "files": "Dosyalar", "windows": "Pencereler", "calendar": "Takvim",
                 "sysinfo": "Sistem bilgisi", "toggles": "Wi-Fi ve ayarlar", "briefing": "Günün özeti",
                 "routine": "Rutinler", "chain": "Birden çok komut", "brightness": "Parlaklık", "power": "Güç",
                 "type_text": "Dikte", "desktop": "Masaüstü", "thanks": "Teşekkür", "help": "Yardım"}
        top = sorted(st.items(), key=lambda x: -x[1])[:8]
        if not top:
            self.stats_box.addWidget(label("Henüz komut yok. Biraz konuşalım!", 13, 400, "text3"))
        mx = max([n for _, n in top] or [1])
        for k, n in top:
            self.stats_box.addWidget(StatRow(names.get(k, k), n, n / mx))

    # -------------------------------------------------------------- AI
    def build_ai(self) -> Page:
        b = self.app.settings["brain"]
        pg = Page("Yapay zeka", "Hexora'nın bilmediği sorular, sohbet ve “panodakini özetle / düzelt / cevap yaz” için.")
        where = Segmented([("local", "Bu bilgisayarda · ücretsiz"), ("gemini", "Gemini · kendi anahtarın"), ("off", "Kapalı")],
                          b.get("ai", "local"))
        where.changed.connect(lambda v: (self.app.set_brain("ai", v), self.refresh_ai()))
        pg.body.addWidget(SettingRow("bolt", "Nerede çalışsın", "", where))

        pg.section("Bu bilgisayarda")
        card = Card(radius=6)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 16, 18, 16)
        cl.setSpacing(8)
        self.ai_title = label("", 16, 600)
        self.ai_text = label("", 13, 400, "text2", wrap=True)
        cl.addWidget(self.ai_title)
        cl.addWidget(self.ai_text)
        row = QHBoxLayout()
        self.ai_btn = Button("Kur ve hazırla", "accent", "download")
        self.ai_btn.clicked.connect(self.app.setup_ai)
        row.addWidget(self.ai_btn)
        self.ai_bar = ProgressBar()
        self.ai_bar.setFixedWidth(240)
        self.ai_bar.hide()
        row.addWidget(self.ai_bar)
        self.ai_step = label("", 12, 400, "text2")
        row.addWidget(self.ai_step)
        row.addStretch(1)
        cl.addLayout(row)
        pg.body.addWidget(card)
        from . import ai as AI
        cur = b.get("local_model") or AI.tag_for(AI.suggested())
        sizes = Segmented([(m[2], m[1]) for m in AI.MODELS], cur if cur in [m[2] for m in AI.MODELS] else "")
        sizes.changed.connect(self.app.set_local_model)
        rec = next(m for m in AI.MODELS if m[0] == AI.suggested())
        desc = " ".join(f"{m[1]}: {m[5]} (~{m[3]:g} GB)" for m in AI.MODELS)
        pg.body.addWidget(SettingRow("chart", "Model boyutu",
                                     f"{desc} Bu bilgisayar için önerilen: {rec[1]} ({AI.ram_gb():.0f} GB bellek).", sizes))
        other = Button("Başka bir model…", "standard", "list")
        other.clicked.connect(lambda: self.ollama_menu(other))
        pg.body.addWidget(SettingRow("list", "Ollama'daki modellerin",
                                     "Ollama'ya kendin indirdiğin başka bir modeli (örneğin qwen3 ya da llama3.2) kullanmak için.", other))
        pg.body.addWidget(label("Model bir kez iner, sonra internetsiz çalışır. Sorular bu bilgisayardan çıkmaz. Programı "
                                "başkalarına verdiğinde herkes kendi bilgisayarında kurar; kimsenin anahtarı gerekmez.",
                                12, 400, "text3", wrap=True))

        pg.section("Belgelerim")
        pg.body.addWidget(label("Seçtiğin klasörlerdeki Word, Excel, PowerPoint, PDF ve metin dosyalarını okur; “kira "
                                "sözleşmemde depozito ne kadar” gibi soruları onlardan cevaplar. Hiçbir şey bilgisayardan çıkmaz.",
                                13, 400, "text2", wrap=True))
        self.docs_box = QVBoxLayout()
        self.docs_box.setSpacing(4)
        pg.body.addLayout(self.docs_box)
        row = QHBoxLayout()
        addf = Button("Klasör ekle", "accent", "folder")
        addf.clicked.connect(self.add_doc_folder)
        row.addWidget(addf)
        rescan = Button("Yeniden tara", "standard", "refresh")
        rescan.clicked.connect(lambda: self.app.index_docs(force=True))
        row.addWidget(rescan)
        self.docs_state = label("", 12, 400, "text2")
        row.addWidget(self.docs_state)
        row.addStretch(1)
        pg.body.addLayout(row)

        pg.section("Gemini")
        self.gem_in = self._line("Gemini API anahtarı", password=True)
        self.gem_in.setText(b.get("gemini_key", ""))
        self.gem_in.setFixedWidth(260)
        self.gem_in.editingFinished.connect(lambda: self.app.set_brain("gemini_key", self.gem_in.text().strip()))
        getk = Button("Ücretsiz anahtar al", "subtle", "link")
        getk.clicked.connect(lambda: self.app.open_url("https://aistudio.google.com/apikey"))
        row = SettingRow("chat", "Kendi anahtarınla",
                         "Daha akıllı cevaplar, internet gerekir. Anahtar yalnızca bu bilgisayarda, ayarlar klasöründe durur.")
        row.controls.addWidget(getk)
        row.controls.addWidget(self.gem_in)
        pg.body.addWidget(row)
        pg.finish()
        return pg

    def add_doc_folder(self):
        d = QFileDialog.getExistingDirectory(self, tt("Klasör ekle"), os.path.expanduser("~"))
        if d:
            self.app.add_doc_folder(d)

    def refresh_docs(self):
        _clear(self.docs_box)
        folders = self.app.settings["brain"].get("doc_folders", [])
        if not folders:
            self.docs_box.addWidget(label("Henüz klasör yok.", 13, 400, "text3"))
        for i, d in enumerate(folders):
            rm = Button("Kaldır", "subtle", "delete")
            rm.clicked.connect(lambda _=False, i=i: self.app.remove_doc_folder(i))
            self.docs_box.addWidget(SettingRow("folder", os.path.basename(d.rstrip("\\/")) or d, d, rm))
        ix = self.app.docs
        if ix.building:
            done, total = ix.progress
            self.docs_state.setText(f"{done}/{total}…")
        else:
            files, parts = ix.stats()
            self.docs_state.setText(f"{files} {'files' if self.app.lang == 'en' else 'dosya'}" if folders else "")

    def refresh_ai(self):
        self.refresh_docs()
        st = self.app.ai_state()
        self.ai_title.setText(st["title"])
        self.ai_text.setText(st["text"])
        self.ai_btn.setVisible(st["button"] is not None and not self.app.ai_busy)
        if st["button"]:
            self.ai_btn.setText(st["button"])
        self.ai_offer.setVisible(st["offer"])

    def ollama_menu(self, anchor):
        m = QMenu(self)
        m.setStyleSheet(self.app.stylesheet())
        names = self.app.local_ai.models()
        if not names:
            m.addAction("Ollama'da model yok ya da Ollama çalışmıyor").setEnabled(False)
        for n in names:
            m.addAction(n, lambda n=n: self.app.set_local_model(n))
        m.exec(anchor.mapToGlobal(QPoint(0, anchor.height() + 4)))

    # -------------------------------------------------------------- smart home and contacts
    def build_smart(self) -> Page:
        h = self.app.settings["home"]
        pg = Page("Akıllı ev ve kişiler",
                  "Işıklarını, prizlerini ve klimanı sesle yönet; WhatsApp ve e-posta taslakları hazırlat.")
        pg.section("Akıllı ev")
        self.hue_ip = self._line("192.168.1.x")
        self.hue_ip.setText(h.get("hue_ip", ""))
        self.hue_ip.setFixedWidth(150)
        find = Button("Bridge'i bul", "subtle", "refresh")
        find.clicked.connect(self.app.find_hue)
        pair = Button("Eşleştir", "accent" if not h.get("hue_key") else "standard", "link")
        pair.clicked.connect(lambda: self.app.pair_hue(self.hue_ip.text().strip()))
        self.hue_row = SettingRow("bulb", "Philips Hue",
                                  "Bridge'in üstündeki yuvarlak düğmeye bas, sonra 30 saniye içinde Eşleştir'e tıkla.")
        self.hue_row.controls.addWidget(find)
        self.hue_row.controls.addWidget(self.hue_ip)
        self.hue_row.controls.addWidget(pair)
        pg.body.addWidget(self.hue_row)
        self.ha_url = self._line("Adres, örn. http://homeassistant.local:8123")
        self.ha_url.setText(h.get("ha_url", ""))
        self.ha_url.setFixedWidth(250)
        self.ha_tok = self._line("Erişim jetonu", password=True)
        self.ha_tok.setText(h.get("ha_token", ""))
        self.ha_tok.setFixedWidth(170)
        for e in (self.ha_url, self.ha_tok):
            e.editingFinished.connect(lambda: self.app.set_home(ha_url=self.ha_url.text().strip(),
                                                                ha_token=self.ha_tok.text().strip()))
        row = SettingRow("house", "Home Assistant",
                         "Tuya, Xiaomi, IKEA, Shelly ve diğerleri Home Assistant üzerinden. Profilinden “Uzun ömürlü "
                         "erişim jetonu” oluştur ve buraya yapıştır.")
        row.controls.addWidget(self.ha_url)
        row.controls.addWidget(self.ha_tok)
        pg.body.addWidget(row)
        head = QHBoxLayout()
        head.addWidget(label("Cihazlar", 14, 600))
        head.addStretch(1)
        ref = Button("Yenile", "subtle", "refresh")
        ref.clicked.connect(lambda: self.refresh_smart(force=True))
        head.addWidget(ref)
        pg.body.addLayout(head)
        self.dev_box = QVBoxLayout()
        self.dev_box.setSpacing(4)
        pg.body.addLayout(self.dev_box)

        pg.section("Kişiler")
        pg.body.addWidget(label("“Anneme geliyorum yaz” ya da “Ahmet'e mail at: rapor hazır” de. Hexora mesajı hazırlar, "
                                "göndermek için sen onaylarsın.", 13, 400, "text2", wrap=True))
        row = QHBoxLayout()
        self.ct_name = self._line("Ad, örn. Annem")
        self.ct_phone = self._line("Telefon, örn. 0532 …")
        self.ct_mail = self._line("E-posta")
        for e in (self.ct_name, self.ct_phone, self.ct_mail):
            row.addWidget(e, 1)
        addc = Button("Ekle", "accent", "add")
        addc.clicked.connect(self.add_contact)
        row.addWidget(addc)
        pg.body.addLayout(row)
        self.ct_box = QVBoxLayout()
        self.ct_box.setSpacing(4)
        pg.body.addLayout(self.ct_box)
        pg.finish()
        self.refresh_contacts()
        return pg

    def add_contact(self):
        n, p, m = self.ct_name.text().strip(), self.ct_phone.text().strip(), self.ct_mail.text().strip()
        if not n or not (p or m):
            self.toast("İki kutuyu da doldur.", "warning", "red")
            return
        self.app.add_contact(n, p, m)
        for e in (self.ct_name, self.ct_phone, self.ct_mail):
            e.clear()

    def refresh_contacts(self):
        _clear(self.ct_box)
        cts = self.app.settings["brain"].get("contacts", [])
        if not cts:
            self.ct_box.addWidget(label("Henüz kişi yok.", 13, 400, "text3"))
        for i, ct in enumerate(cts):
            rm = Button("Kaldır", "subtle", "delete")
            rm.clicked.connect(lambda _=False, i=i: self.app.remove_contact(i))
            self.ct_box.addWidget(SettingRow("person", ct["name"],
                                             " · ".join(x for x in (ct.get("phone"), ct.get("email")) if x), rm))

    def refresh_smart(self, force: bool = False):
        if force:
            self.app.dev._home_cache = None
        _clear(self.dev_box)
        wait = label("…", 13, 400, "text3")
        self.dev_box.addWidget(wait)

        def work():
            devs = self.app.dev.home_devices()
            self.app.b.home.emit(devs)
        threading.Thread(target=work, daemon=True).start()

    def show_devices(self, devs: list):
        _clear(self.dev_box)
        if not devs:
            self.dev_box.addWidget(label("Henüz cihaz yok.", 13, 400, "text3"))
            return
        kind = {"room": "house", "light": "bulb", "switch": "plug", "climate": "bolt"}
        for d in devs[:60]:
            on = Button("Aç", "subtle", None)
            on.clicked.connect(lambda _=False, i=d["id"]: self.app.home_switch(i, True))
            off = Button("Kapat", "subtle", None)
            off.clicked.connect(lambda _=False, i=d["id"]: self.app.home_switch(i, False))
            row = SettingRow(kind.get(d["kind"], "bulb"), d["name"], "Philips Hue" if d["system"] == "hue" else "Home Assistant")
            row.controls.addWidget(on)
            row.controls.addWidget(off)
            self.dev_box.addWidget(row)

    # -------------------------------------------------------------- phone
    def build_phone(self) -> Page:
        pg = Page("Telefon", "Telefonundan konuş ya da yaz; işi bilgisayar yapar, cevabı telefon söyler.")
        card = Card(radius=10)
        cl = QHBoxLayout(card)
        cl.setContentsMargins(22, 20, 26, 20)
        cl.setSpacing(26)
        self.qr = QrView(size=250)
        cl.addWidget(self.qr, 0, Qt.AlignTop)
        steps = QVBoxLayout()
        steps.setSpacing(10)
        for i, txt in enumerate(["Kodu telefonunun kamerasıyla okut.",
                                 "Telefon \"bağlantı gizli değil\" uyarısı verir. Bu Hexora'nın kendi sertifikası: "
                                 "Gelişmiş'e (ya da Ayrıntıları göster'e) dokun ve devam et.",
                                 "Mikrofona dokun ve konuş. İstersen Paylaş › Ana Ekrana Ekle ile uygulama gibi kullan."], 1):
            r = QHBoxLayout()
            r.setSpacing(12)
            num = label(str(i), 13, 700, "accent")
            num.setFixedWidth(16)
            r.addWidget(num, 0, Qt.AlignTop)
            r.addWidget(label(txt, 14, 400, "text", wrap=True), 1)
            steps.addLayout(r)
        steps.addSpacing(6)
        self.phone_info = label("", 12, 400, "text2", wrap=True)
        self.phone_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        steps.addWidget(self.phone_info)
        self.phones = QVBoxLayout()
        self.phones.setSpacing(6)
        steps.addLayout(self.phones)
        brow = QHBoxLayout()
        fw = Button("Güvenlik duvarına izin ver", "standard", "shield")
        fw.setToolTip("Telefon kodu okuyup sayfa açılmıyorsa, genelde Windows Güvenlik Duvarı engelliyordur.")
        fw.clicked.connect(self.app.allow_firewall)
        brow.addWidget(fw)
        if len(self.app.ips) > 1:
            other = Button("Başka adres dene", "standard", "refresh")
            other.clicked.connect(self.app.next_ip)
            brow.addWidget(other)
        newqr = Button("Yeni kod", "subtle", "refresh")
        newqr.clicked.connect(self.app.new_code)
        brow.addWidget(newqr)
        brow.addStretch(1)
        steps.addLayout(brow)
        steps.addStretch(1)
        cl.addLayout(steps, 1)
        pg.body.addWidget(card)
        pg.finish()
        return pg

    def refresh_phone(self):
        a = self.app
        self.qr.set_data(a.phone_url())
        while self.phones.count():
            it = self.phones.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        if a.shots:
            self.phone_info.setText("Telefon ve bilgisayar aynı Wi-Fi'da olmalı. Adres: https://192.168.1.20:47392/")
        elif not a.server:
            self.phone_info.setText(tt("Telefon bağlantısı başlatılamadı: ") + f"{a.server_error}")
        else:
            self.phone_info.setText(f"Telefon ve bilgisayar aynı Wi-Fi'da olmalı. Adres: {a.phone_url(False)}")
        for dev in a.settings["devices"].values():
            row = QHBoxLayout()
            row.addWidget(Glyph("phone", 16, "text2"))
            row.addWidget(label(dev.get("name", "Telefon"), 13, 500), 1)
            rm = Button("Kaldır", "subtle", height=28)
            rm.clicked.connect(lambda _=False, i=dev["id"]: QTimer.singleShot(0, lambda: self.app.remove_phone(i)))
            row.addWidget(rm)
            holder = QWidget()
            holder.setLayout(row)
            self.phones.addWidget(holder)

    # -------------------------------------------------------------- voice & listening
    def build_voice(self) -> Page:
        s = self.app.settings
        pg = Page("Ses ve dinleme")
        pg.section("Dinleme")
        wake = Toggle(s["wake"])
        wake.toggled.connect(lambda on: self.app.set_listen("wake", on))
        self.wake_word = self._line("hexora")
        self.wake_word.setText(s["wake_word"])
        self.wake_word.setFixedWidth(150)
        self.wake_word.editingFinished.connect(lambda: self.app.set_listen("wake_word", self.wake_word.text().strip().lower() or "hexora"))
        row = SettingRow("mic", "“Hey …” deyince dinle",
                         "Sadece “hey” ile birlikte, net söylenince açılır; tek kelime, gürültü ya da başka konuşmalar açmaz.")
        row.controls.addWidget(label("hey", 14, 400, "text2"))
        row.controls.addWidget(self.wake_word)
        row.controls.addWidget(wake)
        pg.body.addWidget(row)
        sens = Segmented([("strict", "Sıkı"), ("normal", "Normal"), ("easy", "Kolay")], s["wake_sensitivity"])
        sens.changed.connect(lambda v: self.app.set_listen("wake_sensitivity", v))
        pg.body.addWidget(SettingRow("mic", "Uyanma hassasiyeti",
                                     "Kendiliğinden açılıyorsa Sıkı'yı, seni zor duyuyorsa Kolay'ı seç.", sens))
        fol = Toggle(s["follow_up"])
        fol.toggled.connect(lambda on: self.app.save("follow_up", on))
        pg.body.addWidget(SettingRow("chat", "Cevaptan sonra dinlemeye devam et",
                                     "Cevabın ardından 5 saniye daha dinler; yeniden “Hey Hexora” demeden devam edebilirsin.", fol))
        eng = Segmented([("vosk", "Hızlı"), ("whisper-base", "Daha iyi"), ("whisper-small", "En iyi")], s["engine"])
        eng.changed.connect(self.app.set_engine)
        pg.body.addWidget(SettingRow("bolt", "Tanıma kalitesi",
                                     "Hızlı: 35 MB, anında. Daha iyi: Whisper, 150 MB. En iyi: Whisper, 480 MB, biraz daha yavaş. "
                                     "Hepsi bu bilgisayarda çalışır.", eng))
        hk_on = Toggle(s["triggers"]["hotkey"].get("on", True))
        self.hk_button = ui.HotkeyButton(s["triggers"]["hotkey"], "Tuşlara bas…")
        self.hk_button.recorded.connect(lambda hk: self.app.set_hotkey(hk))
        hk_on.toggled.connect(lambda on: self.app.set_hotkey(dict(self.app.settings["triggers"]["hotkey"], on=on)))
        row = SettingRow("keyboard", "Konuşma kısayolu", "Her programda çalışır. Değiştirmek için tuşlara tıkla.")
        row.controls.addWidget(self.hk_button)
        row.controls.addWidget(hk_on)
        pg.body.addWidget(row)
        self.mic_btn = Button(s["mic"] or "Windows varsayılanı", "standard", "mic")
        self.mic_btn.clicked.connect(self.mic_menu)
        pg.body.addWidget(SettingRow("mic", "Mikrofon", "", self.mic_btn))

        pg.section("Hexora'nın sesi")
        eng = Segmented([("natural", "Doğal ses"), ("windows", "Windows sesi"), ("eleven", "ElevenLabs")], s["voice_engine"])
        eng.changed.connect(lambda v: self.app.save("voice_engine", v))
        pg.body.addWidget(SettingRow("voice", "Ses motoru",
                                     "Doğal ses: Microsoft'un Türkçe sesleri, ücretsiz, internet gerekir. Windows sesi: "
                                     "internetsiz çalışır. ElevenLabs: kendi hesabınla.", eng))
        who = Segmented([("emel", "Emel"), ("ahmet", "Ahmet")], s["voice"])
        who.changed.connect(lambda v: self.app.save("voice", v))
        pg.body.addWidget(SettingRow("person", "Doğal ses", "Kadın ya da erkek sesi.", who))
        rate = Segmented([("-15", "Yavaş"), ("0", "Normal"), ("15", "Hızlı")], str(s["voice_rate"]))
        rate.changed.connect(lambda v: self.app.save("voice_rate", int(v)))
        pg.body.addWidget(SettingRow("speed", "Konuşma hızı", "", rate))
        self.el_key = self._line("ElevenLabs API anahtarı", password=True)
        self.el_key.setText(s["eleven_key"])
        self.el_key.setFixedWidth(260)
        self.el_key.editingFinished.connect(lambda: self.app.save("eleven_key", self.el_key.text().strip()))
        self.el_voice = Button(s["eleven_voice_name"] or "Ses seç", "standard", "voice")
        self.el_voice.clicked.connect(self.eleven_menu)
        row = SettingRow("voice", "ElevenLabs",
                         "Anahtarın yalnızca bu bilgisayarda, ayarlar klasöründe durur; hiçbir yere yüklenmez.")
        row.controls.addWidget(self.el_key)
        row.controls.addWidget(self.el_voice)
        pg.body.addWidget(row)
        clone = Button("Kaydet ve kopyala", "standard", "mic")
        clone.clicked.connect(self.app.clone_voice)
        files = Button("Dosyadan", "subtle", "folder")
        files.clicked.connect(self.clone_from_files)
        row = SettingRow("person", "Kendi sesim",
                         "Bir dakika kadar kendi sesinle konuş; ElevenLabs bundan sana benzeyen bir ses yapar ve Hexora "
                         "onunla konuşur. ElevenLabs'in ücretli bir planı gerekir.")
        row.controls.addWidget(files)
        row.controls.addWidget(clone)
        pg.body.addWidget(row)
        test = Button("Sesi dinle", "standard", "play")
        test.clicked.connect(lambda: self.app.speak("Merhaba! Ben Hexora. Sesim böyle."))
        beeps = Toggle(s["beeps"])
        beeps.toggled.connect(lambda on: self.app.save("beeps", on))
        row = SettingRow("ring", "Küçük sesler", "Dinlemeye başlarken ve bitirince kısa bir sinyal.")
        row.controls.addWidget(test)
        row.controls.addWidget(beeps)
        pg.body.addWidget(row)
        pg.section("Görünüm")
        ov = Toggle(s["overlay"])
        ov.toggled.connect(lambda on: self.app.save("overlay", on))
        pos = Segmented([("bottom", "Altta"), ("top", "Üstte"), ("right", "Sağ altta")], s["overlay_pos"])
        pos.changed.connect(lambda v: (self.app.save("overlay_pos", v),
                                       self.app.overlay.show_state("sleep", "Önizleme", "Kutu burada görünecek.", 2500)))
        row = SettingRow("chat", "Ekranda küçük kutu", "Dinlerken ve cevap verirken.")
        row.controls.addWidget(pos)
        row.controls.addWidget(ov)
        pg.body.addWidget(row)
        style = Segmented([("bars", "Çubuklar"), ("wave", "Dalga"), ("dots", "Noktalar")], s["meter"])
        style.changed.connect(lambda v: self.app.save("meter", v))
        pg.body.addWidget(SettingRow("voice", "Ses göstergesi", "Sesini gösteren şeridin biçimi.", style))
        pg.finish()
        return pg

    def mic_menu(self):
        m = QMenu(self)
        m.setStyleSheet(self.app.stylesheet())
        m.addAction("Windows varsayılanı", lambda: self.app.set_mic(""))
        mics = E.Ears.microphones()
        if mics:
            m.addSeparator()
        for d in mics:
            m.addAction(d, lambda d=d: self.app.set_mic(d))
        m.exec(self.mic_btn.mapToGlobal(QPoint(0, self.mic_btn.height() + 4)))

    def clone_from_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, tt("Sesimi kopyala"), os.path.expanduser("~"),
                                                "Audio (*.mp3 *.wav *.m4a *.ogg)")
        if paths:
            self.app.clone_voice(paths)

    def eleven_menu(self):
        key = self.el_key.text().strip()
        if not key:
            self.toast("Önce ElevenLabs anahtarını yaz.", "warning", "red")
            return
        try:
            voices = eleven_voices(key)
        except Exception as e:
            self.toast(tt("ElevenLabs'e ulaşamadım: ") + f"{str(e)[:60]}", "warning", "red")
            return
        m = QMenu(self)
        m.setStyleSheet(self.app.stylesheet())
        for vid, name in voices[:40]:
            m.addAction(name, lambda vid=vid, name=name: self.app.set_eleven(vid, name))
        m.exec(self.el_voice.mapToGlobal(QPoint(0, self.el_voice.height() + 4)))

    # -------------------------------------------------------------- settings
    def build_settings(self) -> Page:
        s = self.app.settings
        b = s["brain"]
        pg = Page("Ayarlar")
        self.name_in = self._line("Adın")
        self.name_in.setText(b.get("user_name", ""))
        self.name_in.setFixedWidth(220)
        self.name_in.editingFinished.connect(lambda: self.app.set_brain("user_name", self.name_in.text().strip()))
        pg.body.addWidget(SettingRow("person", "Adın", "Hexora sana adınla seslenir.", self.name_in))
        self.city_in = self._line("İstanbul")
        self.city_in.setText(b.get("city", "İstanbul"))
        self.city_in.setFixedWidth(220)
        self.city_in.editingFinished.connect(lambda: self.app.set_brain("city", self.city_in.text().strip() or "İstanbul"))
        pg.body.addWidget(SettingRow("location", "Şehrin", "Hava durumu için.", self.city_in))
        lang = Segmented([("tr", "Türkçe"), ("en", "English")], s["lang"])
        lang.changed.connect(self.app.set_lang)
        pg.body.addWidget(SettingRow("language", "Dil", "Pencere, konuşma ve Hexora'nın sesi.", lang))
        per = Segmented([("ciddi", "Ciddi"), ("normal", "Normal"), ("kanka", "Kanka")], b.get("persona", "normal"))
        per.changed.connect(lambda v: self.app.set_brain("persona", v))
        pg.body.addWidget(SettingRow("person", "Konuşma tarzı", "Hexora'nın cevaplarının havası.", per))
        theme = Segmented([("system", "Sistem"), ("dark", "Koyu"), ("light", "Açık")], s["theme"])
        theme.changed.connect(self.app.set_theme)
        pg.body.addWidget(SettingRow("brush", "Tema", "", theme))
        auto = Toggle(winapi.autostart_enabled())
        auto.toggled.connect(lambda on: winapi.set_autostart(on))
        pg.body.addWidget(SettingRow("startup", "Windows ile başlat", "Hexora görev çubuğunda seni dinleyerek bekler.", auto))
        tray = Toggle(s["close_to_tray"])
        tray.toggled.connect(lambda on: self.app.save("close_to_tray", on))
        pg.body.addWidget(SettingRow("app", "Kapatınca çalışmaya devam et",
                                     "Pencereyi kapatsan da Hexora görev çubuğundan dinlemeye devam eder.", tray))
        clear = Button("Temizle", "standard", "delete")
        clear.clicked.connect(self.app.clear_history)
        pg.body.addWidget(SettingRow("history", "Konuşma geçmişi", "Son 50 konuşma yalnızca bu bilgisayarda saklanır.", clear))
        q = Button("Kapat", "danger", "power")
        q.clicked.connect(self.app.quit_app)
        pg.body.addWidget(SettingRow("power", "Hexora'yı kapat", "Dinlemeyi durdurur ve Hexora'dan çıkar.", q))
        wiz = Button("Kurulumu yeniden başlat", "standard", "sparkle")
        wiz.clicked.connect(self.app.show_wizard)
        pg.body.addWidget(SettingRow("sparkle", "Kurulum sihirbazı",
                                     "Adını, şehrini, mikrofonu ve yapay zekayı baştan ayarla.", wiz))
        pg.section("Güncellemeler")
        au = Toggle(s["auto_update"])
        au.toggled.connect(lambda on: self.app.save("auto_update", on))
        self.upd_btn = Button("Güncellemeleri denetle", "standard", "sync")
        self.upd_btn.clicked.connect(lambda: self.app.check_update(manual=True))
        row = SettingRow("sync", "Kendiliğinden denetle", "Günde bir kez GitHub'daki yeni sürüme bakar.")
        row.controls.addWidget(self.upd_btn)
        row.controls.addWidget(au)
        pg.body.addWidget(row)
        pg.section("Gizlilik")
        pg.body.addWidget(SettingRow("shield", "Sesin bilgisayarından çıkmaz",
                                     "Konuşma tanıma bu bilgisayarda çalışır. İnternete yalnızca hava, kur, haber, maç, "
                                     "çeviri ve Vikipedi sorularında, doğal ses seçiliyse cevabı seslendirmek için ve "
                                     "Gemini anahtarı girdiysen bilmediği sorularda çıkılır. Telefon bilgisayarla kendi "
                                     "Wi-Fi'ın üzerinden, şifreli konuşur."))
        pg.section("Hakkında")
        gh = Button("GitHub", "standard", "github")
        gh.clicked.connect(lambda: self.app.open_url(GITHUB))
        pg.body.addWidget(SettingRow("info", f"Hexora {__version__}", "Orhan Doğan Kaplan yaptı.", gh))
        pg.finish()
        return pg

    # -------------------------------------------------------------- window
    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), c("bg"))
        x = self.nav.width()
        r = QRectF(x, 0, self.width() - x + 12, self.height() + 12)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(c("stroke"), 1))
        p.setBrush(QColor(255, 255, 255, 6) if W.DARK_MODE else QColor(255, 255, 255, 120))
        p.drawRoundedRect(r, 8, 8)
        p.end()

    def closeEvent(self, e):
        if self.app.settings["close_to_tray"] and self.app.tray.isVisible():
            e.ignore()
            self.hide()
            if not self.app.settings["tray_tip_shown"]:
                self.app.settings["tray_tip_shown"] = True
                self.app.tray.showMessage("Hexora", "Hexora buradan dinlemeye devam ediyor. Seçenekler için sağ tıkla.",
                                          self.app.icon, 4000)
        else:
            e.accept()
            self.app.quit_app()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if getattr(self, "_toasts", None):
            W.restack(self)

    def showEvent(self, e):
        super().showEvent(e)
        if sys.platform == "win32":
            try:
                import ctypes
                hwnd = int(self.winId())
                dark = ctypes.c_int(1 if W.DARK_MODE else 0)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), 4)
                col = QColor(c("bg"))
                ref = ctypes.c_int(col.red() | (col.green() << 8) | (col.blue() << 16))
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(ref), 4)
            except Exception:
                pass

    def toast(self, text, glyph="check", tone="accent", ms=3200, actions=()):
        W.show_toast(self, text, glyph, actions, ms=ms, tone=tone)


# ====================================================================== first-run wizard
READ_ALOUD = {
    "tr": "Merhaba, ben {name}. Bugün hava güzel, ben de bilgisayarımla konuşuyorum. Sabahları kahvemi içip haberlere "
          "bakarım, akşamları müzik dinlerim. Bu cümleleri her zamanki sesimle, acele etmeden okuyorum. Bir, iki, üç, "
          "dört, beş. Kırmızı elma, mavi deniz, yeşil çimen. Yarın görüşmek üzere, kendine iyi bak.",
    "en": "Hello, I'm {name}. The weather is nice today, and I'm talking to my computer. In the morning I drink my "
          "coffee and check the news, in the evening I listen to music. I'm reading these sentences in my usual voice, "
          "without hurrying. One, two, three, four, five. Red apple, blue sea, green grass. See you tomorrow, take care.",
}


class Wizard(QWidget):
    """First run: language, name and city, microphone, speech model, “Hey Hexora”, AI."""

    STEPS = ["welcome", "you", "mic", "model", "wake", "ai", "done"]

    def __init__(self, app: "Hexora"):
        super().__init__(None, Qt.Window | Qt.WindowTitleHint | Qt.WindowCloseButtonHint)
        self.app = app
        self.setWindowTitle(tt("Kurulum sihirbazı"))
        self.setWindowIcon(app.icon)
        self.setFixedSize(640, 520)
        self.setStyleSheet(app.stylesheet())
        self._stream = None
        self._lvl = 0.0
        self.i = 0
        self.build()
        self._tick = W.timer(self, 60, self._update)
        self._tick.start()
        app.b.wake.connect(self._woke)

    def build(self):
        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)
        root = QVBoxLayout(self)
        root.setContentsMargins(36, 30, 36, 24)
        root.setSpacing(14)
        dots = QWidget()
        dots.setFixedHeight(10)
        self.dots = QHBoxLayout(dots)
        self.dots.setContentsMargins(0, 0, 0, 0)
        self.dots.setSpacing(6)
        root.addWidget(dots)
        root.addSpacing(8)
        self.pages = QStackedLayout()
        holder = QWidget()
        holder.setLayout(self.pages)
        root.addWidget(holder, 1)
        for s in self.STEPS:
            self.pages.addWidget(getattr(self, "page_" + s)())
        nav = QHBoxLayout()
        self.back = Button("Geri", "subtle", None)
        self.back.clicked.connect(lambda: self.show_step(self.i - 1))
        self.skip = Button("Atla", "subtle", None)
        self.skip.clicked.connect(lambda: self.show_step(self.i + 1))
        self.next = Button("İleri", "accent", None)
        self.next.clicked.connect(self._next)
        nav.addWidget(self.back)
        nav.addStretch(1)
        nav.addWidget(self.skip)
        nav.addWidget(self.next)
        root.addLayout(nav)
        self.show_step(self.i)

    def _page(self, title: str, text: str = ""):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        lay.addWidget(label(title, 26, 600, display=True))
        if text:
            lay.addWidget(label(text, 14, 400, "text2", wrap=True))
        return w, lay

    def page_welcome(self):
        w, lay = self._page("Hexora'ya hoş geldin",
                            "Hexora bilgisayarını sesinle yönetir: programları açar, müzik çalar, hatırlatır, "
                            "sorularını cevaplar. Birkaç adımda hazırlayalım." if self.app.lang == "tr" else
                            "Hexora runs your computer by voice: opens programs, plays music, reminds you, answers "
                            "questions. Let's get it ready in a few steps.")
        logo = QLabel()
        logo.setPixmap(app_icon_pixmap(128).scaled(84, 84, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        lay.addWidget(logo)
        lang = Segmented([("tr", "Türkçe"), ("en", "English")], self.app.lang)
        lang.changed.connect(self._lang)
        lay.addWidget(label("Dil", 13, 600))
        lay.addWidget(lang)
        lay.addStretch(1)
        return w

    def _lang(self, v):
        self.app.set_lang(v)
        self.setWindowTitle(tt("Kurulum sihirbazı"))
        self.setStyleSheet(self.app.stylesheet())
        self.build()

    def page_you(self):
        w, lay = self._page("Seni tanıyayım")
        b = self.app.settings["brain"]
        self.name = self.app.window._line("Adın")
        self.name.setText(b.get("user_name", ""))
        self.city = self.app.window._line("İstanbul")
        self.city.setText(b.get("city", "İstanbul"))
        lay.addWidget(label("Adın", 13, 600))
        lay.addWidget(self.name)
        lay.addWidget(label("Şehrin", 13, 600))
        lay.addWidget(self.city)
        lay.addWidget(label("Hexora sana adınla seslenir.", 12, 400, "text3"))
        lay.addStretch(1)
        return w

    def page_mic(self):
        w, lay = self._page("Mikrofon testi", "Bir şeyler söyle; çubuk hareket ediyorsa mikrofon çalışıyor."
                            if self.app.lang == "tr" else "Say something; if the bar moves, the microphone works.")
        self.mic_pick = Button(self.app.settings["mic"] or "Windows varsayılanı", "standard", "mic")
        self.mic_pick.clicked.connect(self._mic_menu)
        lay.addWidget(self.mic_pick, 0, Qt.AlignLeft)
        self.mic_bar = ProgressBar()
        lay.addWidget(self.mic_bar)
        self.mic_note = label("", 13, 400, "text2", wrap=True)
        lay.addWidget(self.mic_note)
        lay.addStretch(1)
        return w

    def _mic_menu(self):
        m = QMenu(self)
        m.setStyleSheet(self.app.stylesheet())
        m.addAction(tt("Windows varsayılanı"), lambda: self._set_mic(""))
        for d in E.Ears.microphones():
            m.addAction(d, lambda d=d: self._set_mic(d))
        m.exec(self.mic_pick.mapToGlobal(QPoint(0, self.mic_pick.height() + 4)))

    def _set_mic(self, name):
        self.app.set_mic(name)
        self.mic_pick.setText(name or tt("Windows varsayılanı"))
        self._mic_stop()
        self._mic_start()

    def _mic_start(self):
        try:
            import sounddevice as sd
            dev = self.app.ears._device(sd)

            def cb(indata, *_):
                self._lvl = max(self._lvl * 0.7, float(np.sqrt(np.mean((indata[:, 0].astype(np.float32) / 32768) ** 2))))
            self._stream = sd.InputStream(samplerate=16000, channels=1, dtype="int16", device=dev, callback=cb)
            self._stream.start()
            self.mic_note.setText("")
        except Exception as e:
            self._stream = None
            self.mic_note.setText(f"{tt('Mikrofon açılamadı: ')}{str(e)[:80]}")

    def _mic_stop(self):
        s, self._stream = self._stream, None
        if s:
            try:
                s.stop(); s.close()
            except Exception:
                pass

    def page_model(self):
        w, lay = self._page("Konuşma modeli",
                            "Seni anlamak için konuşma modelini bir kez indirmem gerek (yaklaşık 35 MB). Model bu "
                            "bilgisayarda çalışır; sesin hiçbir yere gönderilmez." if self.app.lang == "tr" else
                            "To understand you I need to download the speech model once (about 40 MB). It runs on "
                            "this computer; your voice is never sent anywhere.")
        self.model_btn = Button("İndir" if self.app.lang == "tr" else "Download", "accent", "download")
        self.model_btn.clicked.connect(self.app.download_model)
        lay.addWidget(self.model_btn, 0, Qt.AlignLeft)
        self.model_bar = ProgressBar()
        lay.addWidget(self.model_bar)
        self.model_note = label("", 13, 400, "text2", wrap=True)
        lay.addWidget(self.model_note)
        lay.addStretch(1)
        return w

    def page_wake(self):
        word = self.app.settings["wake_word"].capitalize()
        w, lay = self._page("“Hey Hexora” dene",
                            f"Normal sesinle “Hey {word}” de. Duyunca burada işaret çıkar." if self.app.lang == "tr" else
                            f"Say “Hey {word}” in your normal voice. A check appears here when I hear it.")
        self.wake_big = label("…", 40, 600, "text3", display=True)
        lay.addWidget(self.wake_big)
        self.wake_note = label("", 13, 400, "text2", wrap=True)
        lay.addWidget(self.wake_note)
        lay.addStretch(1)
        return w

    def _woke(self):
        if self.isVisible() and self.STEPS[self.i] == "wake":
            self.wake_big.setText("✓")
            self.wake_big.setStyleSheet(f"color: {c('green').name()};")
            self.wake_note.setText("Harika, seni duydum." if self.app.lang == "tr" else "Great, I heard you.")

    def page_ai(self):
        w, lay = self._page("Yapay zeka",
                            "Hexora'nın bilmediği sorulara cevap vermesi, dosyaları ve ekranı anlaması için. "
                            "Ücretsiz, bu bilgisayarda çalışır; hesap ya da anahtar gerekmez." if self.app.lang == "tr" else
                            "So Hexora can answer what it doesn't know and understand files and the screen. Free, runs "
                            "on this computer; no account or key needed.")
        self.ai_where = Segmented([("local", "Bu bilgisayarda · ücretsiz"), ("off", "Kapalı")],
                                  "off" if self.app.settings["brain"].get("ai") == "off" else "local")
        self.ai_where.changed.connect(lambda v: self.app.set_brain("ai", v))
        lay.addWidget(self.ai_where)
        self.ai_btn = Button("Kur ve hazırla", "accent", "download")
        self.ai_btn.clicked.connect(self.app.setup_ai)
        lay.addWidget(self.ai_btn, 0, Qt.AlignLeft)
        self.ai_bar = ProgressBar()
        lay.addWidget(self.ai_bar)
        self.ai_note = label("", 13, 400, "text2", wrap=True)
        lay.addWidget(self.ai_note)
        lay.addStretch(1)
        return w

    def page_done(self):
        w, lay = self._page("Hazırsın",
                            f"“Hey {self.app.settings['wake_word'].capitalize()}” de ya da Ctrl + Alt + Boşluk'a bas. "
                            "Neler yapabileceğini “Neler yapabilir” sayfasında görebilirsin." if self.app.lang == "tr" else
                            f"Say “Hey {self.app.settings['wake_word'].capitalize()}” or press Ctrl + Alt + Space. "
                            "See the “What it can do” page for ideas.")
        lay.addStretch(1)
        return w

    def show_step(self, i: int):
        prev = self.STEPS[self.i] if 0 <= self.i < len(self.STEPS) else ""
        if prev == "you" and hasattr(self, "name"):
            self.app.set_brain("user_name", self.name.text().strip())
            self.app.set_brain("city", self.city.text().strip() or "İstanbul")
        self.i = max(0, min(len(self.STEPS) - 1, i))
        step = self.STEPS[self.i]
        self.pages.setCurrentIndex(self.i)
        if step == "mic" and not self._stream and self.app.ears.state == "off":
            self._mic_start()
        elif step != "mic":
            self._mic_stop()
        if step == "wake":
            if not E.model_ready(self.app.folder):
                self.wake_note.setText("Önce konuşma modelini indir." if self.app.lang == "tr" else
                                       "Download the speech model first.")
            elif self.app.ears.state == "off":
                self.app.ears.start()
        self.back.setVisible(self.i > 0)
        self.skip.setVisible(step in ("mic", "model", "wake", "ai"))
        self.next.setText(tt("Bitir") if step == "done" else tt("Başla") if step == "welcome" else tt("İleri"))
        _clear(self.dots)
        for k in range(len(self.STEPS)):
            d = QFrame()
            d.setFixedSize(22 if k == self.i else 8, 8)
            d.setStyleSheet(f"background: {c('accent' if k <= self.i else 'stroke2').name()}; border-radius: 4px;")
            self.dots.addWidget(d)
        self.dots.addStretch(1)

    def _next(self):
        if self.STEPS[self.i] == "done":
            self.close()
            return
        self.show_step(self.i + 1)

    def _update(self):
        if self._stream:
            self.mic_bar.set_value(min(1.0, self._lvl * 12))
            self._lvl *= 0.85
        step = self.STEPS[self.i]
        if step == "model":
            ready = E.model_ready(self.app.folder)
            self.model_btn.setVisible(not ready)
            if ready:
                self.model_bar.set_value(1.0)
                self.model_note.setText("Hazır." if self.app.lang == "tr" else "Ready.")
            else:
                self.model_btn.setEnabled(self.app.window.model_btn.isEnabled())
                self.model_note.setText(self.app.window.model_btn.text() if not self.app.window.model_btn.isEnabled() else "")
                self.model_bar.set_value(getattr(self.app, "_model_frac", 0.0))
        elif step == "ai":
            st = self.app.ai_state()
            self.ai_btn.setVisible(st["button"] is not None and not self.app.ai_busy
                                   and self.app.settings["brain"].get("ai") == "local")
            self.ai_note.setText(getattr(self.app, "_ai_text", "") if self.app.ai_busy else st["title"])
            self.ai_bar.setVisible(self.app.ai_busy or self.app.local_ai_ready())
            self.ai_bar.set_value(1.0 if self.app.local_ai_ready() and not self.app.ai_busy else getattr(self.app, "_ai_frac", 0.0))

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), c("bg"))
        p.end()

    def closeEvent(self, e):
        self._mic_stop()
        self._tick.stop()
        if self.STEPS[self.i] == "you" or hasattr(self, "name"):
            self.app.set_brain("user_name", self.name.text().strip())
            self.app.set_brain("city", self.city.text().strip() or "İstanbul")
        self.app.settings["wizard_done"] = True
        self.app.window.build()
        if not self.app.window.isVisible():
            self.app.show_window()
        super().closeEvent(e)


# ====================================================================== the app
class Bridge(QObject):
    state = Signal(str)
    partial = Signal(str)
    final = Signal(str)
    wake = Signal()
    hotkey = Signal(str)
    reply = Signal(str, str, object)   # (said, source, Reply)
    spoke = Signal()
    devices = Signal()
    model = Signal(int, int)
    model_done = Signal(str)
    ai_step = Signal(str, float)
    ai_done = Signal(str)
    notice = Signal(str, str)
    reveal = Signal(str)
    whisper = Signal(str)
    home = Signal(object)
    docs = Signal(int)
    update = Signal(object, bool)
    toast = Signal(str, str)


class Hexora(QObject):
    def __init__(self, qapp: QApplication, background: bool = False, shots: str = "", device=None):
        super().__init__()
        self.qapp = qapp
        self.shots = shots
        self.settings = Settings()
        self.folder = self.settings.folder
        self.lang = self.settings["lang"] if self.settings["lang"] in ("tr", "en") else "tr"
        i18n.LANG[0] = self.lang
        E.LANG = self.lang
        W.init_fonts()
        self.apply_palette()
        self.icon = app_icon()
        self.b = Bridge()
        if device is None:
            from .device import Device
            device = Device(on_save=self.settings.save)
        self.dev = device
        self.dev.home_cfg = self.settings["home"]
        self.brain = Brain(self.dev, self.settings["brain"])
        from .docs import DocIndex
        self.docs = DocIndex(os.path.join(self.folder, "docindex.json"))
        self.brain.docs = self.docs
        self.wizard = None
        self.ears = E.Ears(self.folder, self.settings.data)
        self.mouth = Mouth(os.path.join(self.folder, "voice-cache"), self.settings.data)
        self.ears.on_state = lambda st: self.b.state.emit(st)
        self.ears.on_partial = lambda t: self.b.partial.emit(t)
        self.ears.on_final = lambda t: self.b.final.emit(t)
        self.ears.on_wake = lambda: self.b.wake.emit()
        self.b.state.connect(lambda st: self._state_changed())
        self.b.partial.connect(self._partial)
        self.b.final.connect(lambda t: self.handle(t, "pc-voice"))
        self.b.wake.connect(self._woke)
        self.b.hotkey.connect(lambda why: self.listen())
        self.b.reply.connect(self._replied)
        self.b.spoke.connect(self._spoke)
        self.b.devices.connect(self._devices_changed)
        self.b.model.connect(self._model_progress)
        self.b.model_done.connect(self._model_done)
        self.b.notice.connect(self._notice)
        self.b.ai_step.connect(self._ai_step)
        self.b.ai_done.connect(self._ai_done)
        self.b.reveal.connect(lambda p: self.dev.open_path(os.path.dirname(p)))
        self.b.whisper.connect(self._whisper_ready)
        self.b.home.connect(lambda devs: self.window.show_devices(devs))
        self.b.docs.connect(self._docs_done)
        self.b.update.connect(self._update_found)
        self.b.toast.connect(lambda text, tone: self.window.toast(text, "warning" if tone == "red" else "check", tone, 6000))
        self.overlay = Overlay(self)
        self._busy = False
        from .ai import LocalAI, suggested, tag_for
        self.local_ai = LocalAI()
        self.ai_busy = False
        if not self.settings["brain"].get("local_model"):
            self.settings["brain"]["local_model"] = tag_for(suggested())
        self._ai_cache = {"t": 0.0, "running": False, "has": False, "installed": False}

        self.server: PhoneServer | None = None
        self.server_error = ""
        self.ips = local_ips()
        if not shots:
            self.start_server()
        self.window = MainWindow(self)
        self.make_tray()
        if shots:
            QTimer.singleShot(300, self.shoot)
            return
        self.listen_single_instance()
        self.keys = triggers.KeyWatch(self.settings.data, lambda why: self.b.hotkey.emit(why))
        self.hook = triggers.KeyboardHook(self.keys)
        self.hook.start()
        if E.model_ready(self.folder):
            self.ears.start()
        self._timers = W.timer(self, 1000, self._check_timers)
        self._timers.start()
        self._ui = W.timer(self, 400, self._state_changed)
        self._ui.start()
        if not background:
            self.window.show()
        threading.Thread(target=self._ai_probe, daemon=True).start()
        if self.settings["brain"].get("doc_folders"):
            QTimer.singleShot(4000, self.index_docs)
        if self.settings["auto_update"] and time.time() - self.settings["last_update_check"] > 20 * 3600:
            QTimer.singleShot(15000, self.check_update)
        if self.settings["welcomed"] and not self.settings["wizard_done"]:
            self.settings["wizard_done"] = True   # people coming from Hexora 2 already set things up
        if not self.settings["wizard_done"] and not background:
            self.settings["welcomed"] = True
            QTimer.singleShot(600, self.show_wizard)

    # -------------------------------------------------------------- listening
    def listen(self):
        if self.ears.state == "off":
            if not E.model_ready(self.folder):
                self.window.show()
                self.window.go("home")
                self.window.toast("Önce Türkçe ses modelini indirmem gerek.", "warning", "red")
                return
            if not self.ears.start():
                self.window.toast(tt("Mikrofon açılamadı: ") + f"{self.ears.error[:80]}", "warning", "red")
                return
        self.mouth.stop()
        self.ears.listen_now()

    def _woke(self):
        if self.settings["beeps"]:
            self.mouth.beep(E.earcon("wake"))
        self.overlay.show_state("listen", "Dinliyorum", "…")
        self._state_changed()

    def _partial(self, t):
        self.overlay.show_state("listen", "Dinliyorum", t)

    def _state_changed(self):
        try:
            self.window.refresh_state()
        except RuntimeError:
            pass
        if self.overlay.isVisible():
            self.overlay.orb.mode = "talk" if self.mouth.speaking else self.overlay.orb.mode

    # -------------------------------------------------------------- understanding & answering
    def handle(self, text: str, source: str):
        """source: pc-voice | pc-typed | phone"""
        text = (text or "").strip()
        if not text:
            if source == "pc-voice":
                if self.settings["beeps"]:
                    self.mouth.beep(E.earcon("error"))
                self.overlay.show_state("sleep", "", "Duyamadım.", 2500)
                self.ears.done()
            return
        self.overlay.show_state("think", tt("Sen"), text)
        self._last_source = source
        threading.Thread(target=lambda: self.b.reply.emit(text, source, self.answer(text, source)), daemon=True).start()

    def answer(self, text: str, source: str = "") -> Reply:
        """The brain's reply; in English mode the command goes in as Turkish and the answer comes back in English."""
        if self.lang != "en":
            return self.brain.ask(text)
        said = text if source == "routine" else english.to_turkish(text, self.dev.translate)
        r = self.brain.ask(said)
        r.text = english.to_english(r.text, self.dev.translate)
        return r

    def _replied(self, said: str, source: str, r: Reply):
        self._remember(said, r, source)
        if r.data.get("copy"):
            QGuiApplication.clipboard().setText(r.data["copy"])
        if r.data.get("image") and source.startswith("pc"):
            self.dev.open_path(r.data["image"])
        self.window.refresh_custom()
        if self.server and not source.startswith("phone"):
            self.server.event("pc-said", said, who="me")
            self.server.event("pc-said", r.text)
        quiet = r.data.get("quiet")
        self.overlay.show_state("talk", f"“{said}”", r.text, 0 if not quiet else 2500)
        if source in ("pc-voice", "pc-typed", "phone-pc") and r.text and not quiet:
            self.speak(r.text)
        else:
            self.overlay.show_state("sleep", f"“{said}”", r.text, 4000)
            self.ears.done()

    def speak(self, text: str):
        self.ears.busy(60)
        self._state_changed()
        self.mouth.say(text, done=lambda: self.b.spoke.emit())

    def _spoke(self):
        self.ears.done()
        self.overlay.orb.mode = "sleep"
        self.overlay._hide.start(3500)
        self._state_changed()
        if self.settings["follow_up"] and getattr(self, "_last_source", "") == "pc-voice" and self.ears.state != "off":
            # keep listening a few seconds for a follow-up, no wake word needed
            QTimer.singleShot(450, lambda: self.ears.listen_now(follow_up=True))

    def _remember(self, said: str, r: Reply, source: str = ""):
        h = self.settings["history"]
        h.append({"who": "me", "text": said, "t": time.time(), "src": source})
        h.append({"who": "hexora", "text": r.text, "err": not r.ok, "t": time.time()})
        self.settings["history"] = h[-100:]
        self.window.refresh_history()

    def _check_timers(self):
        for say in self.brain.due_routines():
            self.handle(say, "routine")
        for t in self.brain.due():
            text = ("Süre doldu!" if t["kind"] == "timer" else f"Hatırlatma: {t['label']}")
            if self.settings["beeps"]:
                self.mouth.beep(E.earcon("alarm"))
            self.overlay.show_state("talk", "⏰", text, 9000)
            self.tray.showMessage("Hexora", text, self.icon, 8000)
            if self.server:
                self.server.event("reminder", text, audio=True)
            QTimer.singleShot(1600, lambda text=text: self.speak(text))

    # -------------------------------------------------------------- the model
    def download_model(self):
        if E.model_ready(self.folder):
            return
        self.window.model_btn.setEnabled(False)
        self.window.model_btn.setText("İndiriliyor…")
        self.window.model_bar.show()

        def work():
            try:
                E.download_model(self.folder, lambda d, t: self.b.model.emit(d, t))
                self.b.model_done.emit("")
            except Exception as e:
                self.b.model_done.emit(str(e) or "indirme başarısız")
        threading.Thread(target=work, daemon=True, name="hexora-model").start()

    def _model_progress(self, done: int, total: int):
        if total:
            self._model_frac = done / total
            self.window.model_bar.set_value(done / total)
            self.window.model_btn.setText(f"İndiriliyor… %{int(done * 100 / total)}")

    def _model_done(self, err: str):
        self.window.model_btn.setEnabled(True)
        if err:
            self.window.model_btn.setText("Tekrar dene")
            self.window.toast(tt("Model indirilemedi: ") + f"{err[:80]}", "warning", "red", 6000)
            return
        self.window.model_bar.hide()
        ok = self.ears.start()
        self._state_changed()
        name = self.settings["brain"].get("user_name")
        hello = f"Merhaba{' ' + name if name else ''}! Artık seni duyabiliyorum. Hey {self.settings['wake_word'].capitalize()} de ve konuş."
        if ok:
            self.speak(hello)
        self.window.toast("Hazır! Artık konuşabilirsin.")

    # -------------------------------------------------------------- phone
    def start_server(self):
        cert = None
        try:
            cert = ensure_cert(self.folder, self.ips)
        except Exception as e:
            self.server_error = str(e)
        srv = PhoneServer(self.settings["devices"], self.settings["port"], cert)
        srv.on_ask = self._phone_ask
        srv.on_hear = self._phone_hear
        srv.make_audio = self.mouth.mp3
        srv.on_devices = lambda: self.b.devices.emit()
        srv.on_link = self._phone_link
        srv.on_file = self._phone_file
        for size in (180, 192, 512):
            srv.icons[f"/icon-{size}.png"] = self._png(app_icon_pixmap(size))
        srv.state["name"] = socket.gethostname()
        srv.state["lang"] = self.lang
        try:
            srv.start()
            self.server = srv
        except OSError as e:
            self.server_error = str(e)
            self.server = None

    def _phone_ask(self, text: str, dev: dict, pc_voice: bool) -> dict:
        r = self.answer(text, "phone")
        self.b.reply.emit(text, "phone-pc" if pc_voice else "phone", r)
        out = {"text": r.text, "ok": r.ok, "kind": r.kind}
        if r.data.get("image") and self.server:
            jpg = self._jpeg(r.data["image"])
            if jpg:
                out["image"] = self.server.image_url(jpg)
        return out

    @staticmethod
    def _jpeg(path: str) -> bytes | None:
        from PySide6.QtGui import QImage
        img = QImage(path)
        if img.isNull():
            return None
        if img.width() > 1600:
            img = img.scaledToWidth(1600, Qt.SmoothTransformation)
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly)
        img.save(buf, "JPEG", 82)
        return bytes(ba)

    def _phone_link(self, url: str, dev: dict) -> bool:
        ok = self.dev.open_url(url)
        self.b.notice.emit(f"{dev.get('name', 'Telefon')} bir link gönderdi", url[:80])
        return ok

    def _phone_file(self, path: str, dev: dict):
        self.b.notice.emit(f"{dev.get('name', 'Telefon')} bir dosya gönderdi", os.path.basename(path))
        self.b.reveal.emit(path)

    def _notice(self, top: str, text: str):
        self.overlay.show_state("sleep", top, text, 5000)
        self.tray.showMessage("Hexora", f"{top}: {text}", self.icon, 5000)

    def _phone_hear(self, pcm: bytes) -> str:
        try:
            import vosk
            if self.ears._model is None:
                if not E.model_ready(self.folder):
                    return ""
                self.ears._model = vosk.Model(E.model_dir(self.folder))
            rec = vosk.KaldiRecognizer(self.ears._model, 16000)
            rec.AcceptWaveform(pcm)
            return json.loads(rec.FinalResult()).get("text", "")
        except Exception:
            return ""

    def phone_url(self, pair: bool = True) -> str:
        if self.shots:
            return "https://192.168.1.20:47392/" + ("#k=Xb7-q2Kd" if pair else "")
        if not self.server:
            return "https://hexora.invalid/"
        return self.server.url(self.ips[0], pair)

    def new_code(self):
        if self.server:
            self.server.new_pair_code()
        self.window.refresh_phone()

    def next_ip(self):
        self.ips = self.ips[1:] + self.ips[:1]
        if self.server:
            self.server.stop()
            self.server = None
        self.start_server()
        self.window.refresh_phone()
        self.window.toast(f"Artık {self.ips[0]} kullanılıyor")

    def allow_firewall(self):
        port = self.server.port if self.server else self.settings["port"]
        if winapi.allow_firewall(port):
            self.window.toast("Güvenlik duvarı izni eklendi. Kodu tekrar okut.")
        else:
            self.window.toast("Windows izni eklemedi.", "warning", "red")

    def remove_phone(self, dev_id: str):
        if self.server:
            self.server.remove(dev_id)
        self.window.refresh_phone()

    def _devices_changed(self):
        self.settings.save()
        self.window.refresh_phone()

    # -------------------------------------------------------------- settings actions
    def save(self, key, value):
        self.settings[key] = value

    def set_brain(self, key, value):
        self.settings["brain"][key] = value
        self.settings.save()

    def set_listen(self, key, value):
        self.settings[key] = value
        if self.ears.state != "off":
            self.ears.restart()
        self._state_changed()

    def set_mic(self, name: str):
        self.settings["mic"] = name
        self.window.mic_btn.setText(name or "Windows varsayılanı")
        if E.model_ready(self.folder) and not self.ears.restart():
            self.window.toast(tt("Mikrofon açılamadı: ") + f"{self.ears.error[:80]}", "warning", "red")

    def set_hotkey(self, hk: dict):
        t = dict(self.settings["triggers"])
        t["hotkey"] = hk
        self.settings["triggers"] = t
        self._state_changed()

    def set_eleven(self, vid: str, name: str):
        self.settings.data["eleven_voice"] = vid
        self.settings.data["eleven_voice_name"] = name
        self.settings["voice_engine"] = "eleven"
        self.window.el_voice.setText(name)
        self.speak("Merhaba! Ben Hexora. Bu sesle konuşacağım.")

    # -------------------------------------------------------------- language
    def set_lang(self, v: str):
        if v not in ("tr", "en") or v == self.lang:
            return
        self.lang = v
        self.settings["lang"] = v
        i18n.LANG[0] = v
        E.LANG = v
        self.ears.stop()
        self.ears._model = None
        self.ears._words = None
        self.rebuild()
        if E.model_ready(self.folder):
            self.ears.start()
        elif not self.wizard or not self.wizard.isVisible():
            self.window.toast("Konuşma modelini indiriyorum…" if v == "tr" else "Downloading the English speech model…",
                              "download")
            self.download_model()
        self._state_changed()
        if self.server:
            self.server.set_state(lang=v)

    # -------------------------------------------------------------- my documents
    def index_docs(self, force: bool = False):
        folders = [d for d in self.settings["brain"].get("doc_folders", []) if os.path.isdir(d)]
        if force:
            self.docs.files = {}
        self.docs.build(folders, lambda n: self.b.docs.emit(n))
        QTimer.singleShot(300, self._docs_tick)

    def _docs_tick(self):
        try:
            self.window.refresh_docs()
        except RuntimeError:
            return
        if self.docs.building:
            QTimer.singleShot(500, self._docs_tick)

    def _docs_done(self, n: int):
        try:
            self.window.refresh_docs()
        except RuntimeError:
            pass

    def add_doc_folder(self, d: str):
        b = self.settings["brain"]
        folders = list(b.get("doc_folders", []))
        if d not in folders:
            folders.append(d)
        self.set_brain("doc_folders", folders)
        self.index_docs()

    def remove_doc_folder(self, i: int):
        folders = list(self.settings["brain"].get("doc_folders", []))
        if 0 <= i < len(folders):
            folders.pop(i)
        self.set_brain("doc_folders", folders)
        self.index_docs()

    # -------------------------------------------------------------- smart home and contacts
    def set_home(self, **kw):
        h = dict(self.settings["home"])
        h.update(kw)
        self.settings["home"] = h
        self.dev.home_cfg = h
        self.dev._home_cache = None

    def find_hue(self):
        def work():
            from .home import hue_discover
            ips = hue_discover()
            if ips:
                self.set_home(hue_ip=ips[0])
                self.b.toast.emit(("Bridge bulundu: " if self.lang == "tr" else "Bridge found: ") + ips[0], "accent")
                QTimer.singleShot(0, lambda: self.window.hue_ip.setText(ips[0]))
            else:
                self.b.toast.emit("Bridge bulunamadı. Adresini Hue uygulamasından yazabilirsin." if self.lang == "tr"
                                  else "No bridge found. You can type its address from the Hue app.", "red")
        threading.Thread(target=work, daemon=True).start()

    def pair_hue(self, ip: str):
        if not ip:
            self.find_hue()
            return

        def work():
            from .home import hue_pair
            key = hue_pair(ip)
            if key:
                self.set_home(hue_ip=ip, hue_key=key)
                self.b.toast.emit("Philips Hue bağlandı." if self.lang == "tr" else "Philips Hue connected.", "accent")
                self.b.home.emit(self.dev.home_devices())
            else:
                self.b.toast.emit("Eşleşmedi. Bridge'in düğmesine basıp 30 saniye içinde tekrar dene." if self.lang == "tr"
                                  else "Not paired. Press the bridge button and try again within 30 seconds.", "red")
        threading.Thread(target=work, daemon=True).start()

    def home_switch(self, dev_id: str, on: bool):
        threading.Thread(target=lambda: self.dev.home_set([dev_id], on=on), daemon=True).start()

    def add_contact(self, name: str, phone: str, email: str):
        cts = list(self.settings["brain"].get("contacts", []))
        cts.append({"name": name, "phone": phone, "email": email})
        self.set_brain("contacts", cts)
        self.window.refresh_contacts()
        self.window.toast("Kişi eklendi.")

    def remove_contact(self, i: int):
        cts = list(self.settings["brain"].get("contacts", []))
        if 0 <= i < len(cts):
            cts.pop(i)
        self.set_brain("contacts", cts)
        self.window.refresh_contacts()

    # -------------------------------------------------------------- voice clone
    def clone_voice(self, paths: list[str] | None = None):
        key = self.settings["eleven_key"]
        if not key:
            self.window.toast("Önce ElevenLabs anahtarını yaz.", "warning", "red")
            return
        name = self.settings["brain"].get("user_name") or ("Ben" if self.lang == "tr" else "Me")
        if not paths:
            text = READ_ALOUD[self.lang].format(name=name)
            self.overlay.show_state("listen", "Sesini kaydediyorum · 40 sn" if self.lang == "tr" else
                                    "Recording your voice · 40 s", text, 41000)
            self.window.toast(("Ekrandaki yazıyı yüksek sesle oku: " if self.lang == "tr" else "Read the text on screen aloud: ")
                              + text[:90] + "…", "mic", ms=40000)
        was_on = self.ears.state != "off"
        self.ears.stop()

        def work():
            try:
                if paths:
                    samples = []
                    for p in paths[:10]:
                        with open(p, "rb") as f:
                            samples.append((os.path.basename(p), f.read()))
                else:
                    sd_dev = None
                    if self.settings["mic"]:
                        import sounddevice as sd
                        sd_dev = self.ears._device(sd)
                    x = record(40, 22050, sd_dev, lambda v: setattr(self.mouth, "level", v))
                    if len(x) < 22050 * 10 or float(np.abs(x).max(initial=0)) < 0.02:
                        raise RuntimeError("ses duyulmadı" if self.lang == "tr" else "no voice heard")
                    samples = [("hexora-kayit.wav", wav_bytes(x, 22050))]
                vid = eleven_clone(key, f"Hexora · {name}", samples)
                self.settings.data["eleven_voice"] = vid
                self.settings.data["eleven_voice_name"] = f"Hexora · {name}"
                self.settings["voice_engine"] = "eleven"
                self.b.toast.emit("Sesin hazır. Hexora artık seninle aynı sesle konuşuyor." if self.lang == "tr"
                                  else "Your voice is ready. Hexora now speaks with it.", "accent")
                self.b.notice.emit("ElevenLabs", "✓")
                QTimer.singleShot(0, lambda: self.speak("Merhaba! Bu artık benim yeni sesim." if self.lang == "tr"
                                                        else "Hello! This is my new voice."))
            except Exception as e:
                self.b.toast.emit(("Ses kopyalanamadı: " if self.lang == "tr" else "Voice clone failed: ") + str(e)[:100], "red")
            finally:
                if was_on:
                    QTimer.singleShot(0, self.ears.start)
        threading.Thread(target=work, daemon=True, name="hexora-clone").start()

    # -------------------------------------------------------------- updates
    def check_update(self, manual: bool = False):
        def work():
            try:
                info = update.check(__version__)
            except Exception:
                info = None
                if manual:
                    self.b.toast.emit("GitHub'a ulaşamadım." if self.lang == "tr" else "Couldn't reach GitHub.", "red")
                    return
            self.settings["last_update_check"] = time.time()
            self.b.update.emit(info, manual)
        threading.Thread(target=work, daemon=True).start()

    def _update_found(self, info, manual: bool):
        if not info:
            if manual:
                self.window.toast(("Hexora güncel (" if self.lang == "tr" else "Hexora is up to date (") + __version__ + ").")
            return
        if not manual and info["version"] == self.settings["skipped_version"]:
            return
        v = info["version"]
        text = (f"Hexora {v} çıktı." if self.lang == "tr" else f"Hexora {v} is out.")
        actions = [(tt("Güncelle"), lambda: self.install_update(info)),
                   ("Atla" if self.lang == "tr" else "Skip", lambda: self.save("skipped_version", v))]
        self.window.toast(text, "sync", ms=20000, actions=actions)
        self.tray.showMessage("Hexora", text, self.icon, 6000)

    def install_update(self, info: dict):
        if not update.frozen() or not info.get("installer"):
            self.open_url(info.get("page") or GITHUB + "/releases/latest")
            return
        self.window.toast("Güncelleme indiriliyor…" if self.lang == "tr" else "Downloading the update…", "download", ms=60000)

        def work():
            try:
                if update.install(info):
                    QTimer.singleShot(0, self.quit_app)
            except Exception as e:
                self.b.toast.emit(("Güncellenemedi: " if self.lang == "tr" else "Update failed: ") + str(e)[:80], "red")
        threading.Thread(target=work, daemon=True).start()

    # -------------------------------------------------------------- first run
    def show_wizard(self):
        if self.wizard and self.wizard.isVisible():
            self.wizard.raise_()
            return
        self.wizard = Wizard(self)
        g = QGuiApplication.primaryScreen().availableGeometry()
        self.wizard.move(g.center() - self.wizard.rect().center())
        self.wizard.show()
        self.wizard.raise_()
        self.wizard.activateWindow()

    # -------------------------------------------------------------- the AI on this PC
    def _ai_probe(self):
        """Look at Ollama in the background (it can take a moment) and warm the model up."""
        a = self.local_ai
        tag = self.settings["brain"].get("local_model")
        running = a.running()
        if not running and a.installed() and self.settings["brain"].get("ai") == "local":
            running = a.start(15)
        has = running and a.has(tag)
        self._ai_cache = {"t": time.time(), "running": running, "has": has, "installed": a.installed()}
        if has and self.settings["brain"].get("ai") == "local":
            a.warm(tag)
        self.b.ai_step.emit("", -2)  # just a refresh

    def ai_state(self) -> dict:
        b = self.settings["brain"]
        c = self._ai_cache
        tag = b.get("local_model")
        offer = b.get("ai") == "local" and not c["has"] and not b.get("ai_offer_hidden") and not self.shots
        if self.shots:
            return {"title": "Hazır · Dengeli (gemma3:4b)", "text": "Bu bilgisayarda çalışıyor. Bilmediği sorularda devreye girer.",
                    "button": None, "offer": False}
        if self.ai_busy:
            return {"title": "Hazırlanıyor…", "text": "Bu bir kez yapılır. Bu sırada Hexora'yı kullanmaya devam edebilirsin.",
                    "button": None, "offer": False}
        if c["has"]:
            return {"title": f"Hazır · {tag}", "text": "Bu bilgisayarda çalışıyor. Hexora'nın bilmediği sorularda devreye girer.",
                    "button": None, "offer": False}
        if c["installed"]:
            return {"title": "Model henüz inmedi", "text": f"Ollama kurulu. {tag} modelini indirmek gerekiyor.",
                    "button": "Modeli indir", "offer": offer}
        return {"title": "Kurulu değil", "text": "Hexora, Ollama'yı (ücretsiz, açık kaynak yapay zeka motoru) ve seçtiğin modeli "
                "kendisi kurar. Windows bir onay sorabilir.", "button": "Kur ve hazırla", "offer": offer}

    def local_ai_ready(self) -> bool:
        return bool(self._ai_cache.get("has"))

    def setup_ai(self):
        if self.ai_busy:
            return
        self.ai_busy = True
        tag = self.settings["brain"].get("local_model")
        self.window.ai_bar.show()
        self.window.refresh_ai()

        def work():
            a = self.local_ai
            step = lambda t, f: self.b.ai_step.emit(t, f)  # noqa: E731
            if not a.installed() or not a.running():
                if not a.install(step):
                    self.b.ai_done.emit(a.status or "Ollama kurulamadı")
                    return
            if not a.has(tag) and not a.pull(tag, step):
                self.b.ai_done.emit(a.status or "model inmedi")
                return
            self.b.ai_done.emit("")
        threading.Thread(target=work, daemon=True, name="hexora-ai-setup").start()

    def _ai_step(self, text: str, frac: float):
        if frac == -2:
            try:
                self.window.refresh_ai()
            except RuntimeError:
                pass
            return
        self._ai_text = text
        self.window.ai_step.setText(text)
        if frac >= 0:
            self._ai_frac = frac
            self.window.ai_bar.set_value(frac)

    def _ai_done(self, err: str):
        self.ai_busy = False
        self.window.ai_bar.hide()
        self.window.ai_step.setText("")
        if err:
            self.window.toast(tt("Yapay zeka hazırlanamadı: ") + f"{err[:80]}", "warning", "red", 8000)
        else:
            self.set_brain("ai", "local")
            self.window.toast("Yapay zeka hazır. Artık her şeyi sorabilirsin.")
        threading.Thread(target=self._ai_probe, daemon=True).start()

    def set_local_model(self, tag: str):
        self.set_brain("local_model", tag)
        threading.Thread(target=self._ai_probe, daemon=True).start()
        if self._ai_cache.get("installed") and not self.local_ai.has(tag):
            self.window.toast(f"{tag} indirilecek.", "download")
            self.setup_ai()

    def set_engine(self, v: str):
        if v.startswith("whisper"):
            try:
                import faster_whisper  # noqa: F401
            except Exception:
                self.settings["engine"] = "vosk"
                self.window.toast("Gelişmiş tanıyıcı bu kurulumda yok (Python sürümün desteklemiyor). "
                                  "Hızlı tanıma ile devam ediyorum.", "warning", "red", 8000)
                QTimer.singleShot(300, self.rebuild)
                return
        self.settings["engine"] = v
        if v.startswith("whisper"):
            self.window.toast("Gelişmiş tanıma modeli hazırlanıyor (ilk seferde iner)…", "download", ms=6000)
            self.ears.prepare_whisper(lambda err: self.b.whisper.emit(err))

    def _whisper_ready(self, err: str):
        if err:
            self.settings["engine"] = "vosk"
            self.window.toast(tt("Gelişmiş model hazırlanamadı, hızlı tanımaya döndüm: ") + f"{err[:70]}", "warning", "red", 7000)
        else:
            self.window.toast("Gelişmiş tanıma hazır.")

    def add_ics(self, url: str):
        url = url.strip()
        if not url.lower().startswith(("http://", "https://", "webcal://")):
            self.window.toast("Bu bir takvim bağlantısına benzemiyor.", "warning", "red")
            return
        urls = list(self.settings["brain"].get("ics_urls", []))
        if url not in urls:
            urls.append(url)
        self.set_brain("ics_urls", urls)
        self.window.ics_in.clear()
        self.window.refresh_calendar()
        self.window.toast("Takvim bağlandı.")

    def remove_ics(self, i: int):
        urls = list(self.settings["brain"].get("ics_urls", []))
        if 0 <= i < len(urls):
            urls.pop(i)
        self.set_brain("ics_urls", urls)
        self.window.refresh_calendar()

    def add_fix(self, heard: str, meant: str):
        heard, meant = heard.strip(), meant.strip()
        if not heard or not meant:
            self.window.toast("İki kutuyu da doldur.", "warning", "red")
            return
        fixes = list(self.settings["brain"].get("fixes", []))
        fixes.append({"heard": heard, "meant": meant})
        self.set_brain("fixes", fixes)
        self.window.fix_heard.clear()
        self.window.fix_meant.clear()
        self.window.refresh_fixes()
        self.window.toast("Öğrendim.")

    def remove_fix(self, i: int):
        fixes = list(self.settings["brain"].get("fixes", []))
        if 0 <= i < len(fixes):
            fixes.pop(i)
        self.set_brain("fixes", fixes)
        self.window.refresh_fixes()

    def remove_routine(self, i: int):
        rs = list(self.settings["brain"].get("routines", []))
        if 0 <= i < len(rs):
            rs.pop(i)
        self.set_brain("routines", rs)
        self.window.refresh_custom()

    def save_custom(self, i, cmd: dict):
        cmds = list(self.settings["brain"].get("custom", []))
        if i is None:
            cmds.append(cmd)
        else:
            cmds[i] = cmd
        self.set_brain("custom", cmds)
        self.window.refresh_custom()
        self.window.toast("Komut kaydedildi.")

    def remove_custom(self, i: int):
        cmds = list(self.settings["brain"].get("custom", []))
        if 0 <= i < len(cmds):
            cmds.pop(i)
        self.set_brain("custom", cmds)
        self.window.refresh_custom()

    def clear_history(self):
        self.settings["history"] = []
        self.window.refresh_history()
        self.window.toast("Geçmiş temizlendi.")

    def open_url(self, url: str):
        self.dev.open_url(url)

    # -------------------------------------------------------------- look
    def apply_palette(self):
        theme = self.settings["theme"]
        dark = winapi.system_dark() if theme == "system" else theme == "dark"
        W.set_palette(dark, winapi.system_accent() or "#0067c0", False)

    def stylesheet(self) -> str:
        P = W.P
        return f"""
        QWidget {{ color: {P['text']}; }}
        QScrollArea, QWidget#pageInner {{ background: transparent; border: 0; }}
        QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px 2px; }}
        QScrollBar::handle:vertical {{ background: {P['text3']}; border-radius: 3px; min-height: 30px; margin: 0 2px; }}
        QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}
        QToolTip {{ background: {P['card2']}; color: {P['text']}; border: 1px solid {P['stroke2']}; padding: 4px 8px; border-radius: 4px; }}
        QMenu {{ background: {P['card2']}; border: 1px solid {P['stroke2']}; border-radius: 8px; padding: 4px; }}
        QMenu::item {{ padding: 7px 28px 7px 12px; border-radius: 4px; margin: 1px 0; }}
        QMenu::item:selected {{ background: {P['hover']}; }}
        QMenu::separator {{ height: 1px; background: {P['stroke2']}; margin: 4px 6px; }}
        """

    def set_theme(self, theme: str):
        self.settings["theme"] = theme
        QTimer.singleShot(260, self.rebuild)

    def rebuild(self):
        self.apply_palette()
        self.window.build()
        self.window.update()
        self.make_tray_menu()

    # -------------------------------------------------------------- tray
    def make_tray(self):
        self.tray = QSystemTrayIcon(self.icon, self)
        self.tray.setToolTip("Hexora")
        self.tray.activated.connect(self._tray_click)
        self.make_tray_menu()
        self.tray.show()

    def make_tray_menu(self):
        m = QMenu()
        m.setStyleSheet(self.stylesheet())
        m.addAction("Dinle", self.listen)
        m.addAction("Hexora'yı göster", self.show_window)
        m.addSeparator()
        m.addAction("Kapat", self.quit_app)
        self._menu = m
        self.tray.setContextMenu(m)

    def _tray_click(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.window.isVisible() and not self.window.isMinimized():
                self.window.hide()
            else:
                self.show_window()

    def show_window(self):
        self.window.showNormal()
        self.window.raise_()
        self.window.activateWindow()

    def quit_app(self):
        self.mouth.stop()
        self.ears.stop()
        if hasattr(self, "hook"):
            self.hook.stop()
        if self.server:
            self.server.stop()
        self.overlay.hide()
        self.tray.hide()
        self.qapp.quit()

    # -------------------------------------------------------------- single instance
    def listen_single_instance(self):
        name = f"Hexora-{getpass.getuser()}"
        QLocalServer.removeServer(name)
        self.local = QLocalServer(self)
        self.local.newConnection.connect(self._on_local)
        self.local.listen(name)

    def _on_local(self):
        sock = self.local.nextPendingConnection()

        def read():
            try:
                msg = json.loads(bytes(sock.readAll()).decode() or "{}")
            except ValueError:
                msg = {}
            if not msg.get("background"):
                self.show_window()
        sock.readyRead.connect(read)

    # -------------------------------------------------------------- README pictures
    def shoot(self):
        os.makedirs(self.shots, exist_ok=True)
        self.window.resize(1180, 860)
        self.window.show()
        t0 = time.time() - 3600
        self.settings.data["history"] = [
            {"who": "me", "text": "Günaydın", "t": t0}, {"who": "hexora", "text": "Günaydın Orhan. Bugün 11 Aralık 2026, Cuma. İstanbul'da hava parçalı bulutlu, en yüksek 14 derece. Takviminde 2 şey var, ilki 10:00 Ekip toplantısı. Dolar 42,48 lira."},
            {"who": "me", "text": "Spotify'ı aç ve sesi yüzde otuz yap", "t": t0 + 600}, {"who": "hexora", "text": "Spotify açılıyor. Ses yüzde 30."},
            {"who": "me", "text": "Tarkan'dan Şımarık çal", "t": t0 + 1300, "src": "phone"}, {"who": "hexora", "text": "Tarkan Şımarık çalınıyor."},
            {"who": "me", "text": "Yarın saat üçte dişçi randevusu ekle", "t": t0 + 2400},
            {"who": "hexora", "text": "Yarın 15:00 için takvime ekledim: Dişçi randevusu."},
            {"who": "me", "text": "Kapı İngilizce ne demek", "t": t0 + 3000, "src": "pc-typed"}, {"who": "hexora", "text": "Kapı İngilizcesi: door"},
            {"who": "me", "text": "Bulutlar neden mor", "t": t0 + 3300}, {"who": "hexora", "text": "Bunu henüz bilmiyorum. 'Neler yapabilirsin' diyebilirsin.", "err": True}]
        self.settings.data["brain"]["stats"] = {"open_app": 42, "volume": 31, "media": 27, "weather": 15, "reminder": 11,
                                                "currency": 9, "play_music": 8, "calendar": 6}
        import datetime as _dt
        self.settings.data["brain"]["daily"] = {(_dt.date.today() - _dt.timedelta(days=k)).isoformat(): n
                                                for k, n in enumerate([14, 22, 9, 17, 25, 11, 19])}
        self.settings.data["brain"]["routines"] = [{"days": [0, 1, 2, 3, 4], "time": "09:00", "say": "iş modu",
                                                    "when_say": "Hafta içi her gün", "last": ""}]
        self.settings.data["brain"]["contacts"] = [{"name": "Annem", "phone": "0532 000 00 00", "email": ""},
                                                   {"name": "Ahmet", "phone": "", "email": "ahmet@ornek.com"}]
        self.dev.home_devices = lambda: [{"id": "1", "name": "Salon", "kind": "room", "system": "hue"},
                                         {"id": "2", "name": "Yatak odası", "kind": "room", "system": "hue"},
                                         {"id": "3", "name": "Kahve makinesi", "kind": "switch", "system": "ha"},
                                         {"id": "4", "name": "Klima", "kind": "climate", "system": "ha"}]
        plan = [("dark", "home"), ("dark", "can"), ("dark", "custom"), ("dark", "stats"), ("dark", "phone"),
                ("dark", "voice"), ("dark", "smart"), ("light", "home"), ("light", "settings"), ("en", "home")]

        def step(i=0):
            if i >= len(plan):
                self.overlay.show_state("listen", "Dinliyorum", "Yarın sabah dokuzda toplantıyı hatırlat")
                om = self.overlay.meter
                om._t.stop()
                om.hist = [abs(math.sin(i * 0.8) * math.sin(i * 0.3 + 1)) * 0.9 + 0.05 for i in range(om.n)]
                QTimer.singleShot(700, lambda: (self.overlay.grab().save(os.path.join(self.shots, "overlay.png")),
                                                self.qapp.quit()))
                return
            theme, page = plan[i]
            if theme == "en":
                self.lang = "en"
                i18n.LANG[0] = "en"
                self.settings.data["history"] = [
                    {"who": "me", "text": "Good morning", "t": t0}, {"who": "hexora", "text": "Good morning Orhan. It's Friday, December 11. Partly cloudy in Istanbul, high of 14 degrees. You have 2 things on your calendar, first a team meeting at 10:00."},
                    {"who": "me", "text": "Open Spotify and set volume to 30", "t": t0 + 600}, {"who": "hexora", "text": "Opening Spotify. Volume 30 percent."},
                    {"who": "me", "text": "Turn off the living room lights", "t": t0 + 1300, "src": "phone"}, {"who": "hexora", "text": "Living room lights are off."},
                    {"who": "me", "text": "How much is the deposit in my lease", "t": t0 + 2400}, {"who": "hexora", "text": "According to kira-sozlesmesi.docx, the deposit is two months' rent: 20,000 TL."}]
                theme = "dark"
                self.settings.data["theme"] = "light"
            if self.settings["theme"] != theme:
                self.settings.data["theme"] = theme
                self.rebuild()
            self.window.refresh_history()
            self.window.refresh_custom()
            self.window.go(page)
            self.window.meter.mode = "listen" if page == "home" else "sleep"
            self.window.refresh_state()

            def wave():  # a believable voice shape for the picture
                m = self.window.meter
                m._t.stop()
                m.mode = "listen" if page == "home" else "sleep"
                m.hist = [abs(math.sin(i * 0.55) * math.sin(i * 0.17 + 1)) * 0.9 + 0.05 for i in range(m.n)]
                m.update()
            QTimer.singleShot(1200, wave)
            name = f"{page}-en" if self.lang == "en" else f"{page}-{theme}"
            QTimer.singleShot(1300, lambda: (self.window.grab().save(os.path.join(self.shots, f"{name}.png")),
                                             step(i + 1)))
        self.settings.data["theme"] = "dark"
        self.rebuild()
        step()

    @staticmethod
    def _png(pm) -> bytes:
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly)
        pm.save(buf, "PNG")
        return bytes(ba)


# ====================================================================== entry point
def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    background = "--background" in argv
    if hasattr(Qt, "HighDpiScaleFactorRoundingPolicy"):
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Hexora.App")
        except Exception:
            pass
    qapp = QApplication(argv[:1])
    qapp.setApplicationName("Hexora")
    qapp.setQuitOnLastWindowClosed(False)

    if "--write-icon" in argv:
        path = argv[argv.index("--write-icon") + 1]
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "wb") as f:
            f.write(winapi.png_to_ico(Hexora._png(app_icon_pixmap(256))))
        return 0
    if "--install" in argv:
        exe, args = winapi.launch_target()
        os.makedirs(winapi.data_dir(), exist_ok=True)
        ico = os.path.join(winapi.data_dir(), "hexora.ico")
        with open(ico, "wb") as f:
            f.write(winapi.png_to_ico(Hexora._png(app_icon_pixmap(256))))
        for folder in (winapi.known_folder("programs"), winapi.known_folder("desktop")):
            winapi.create_shortcut(os.path.join(folder, "Hexora.lnk"), exe, args, ico, os.path.dirname(exe), "Hexora")
        return 0
    if "--screenshots" in argv:
        i = argv.index("--screenshots")
        out = argv[i + 1] if len(argv) > i + 1 else "shots"

        class Quiet:  # no PC access while taking pictures
            def __getattr__(self, name):
                return lambda *a, **k: None
        app = Hexora(qapp, True, os.path.abspath(out), device=Quiet())
        qapp._hexora = app
        return qapp.exec()

    sock = QLocalSocket()
    sock.connectToServer(f"Hexora-{getpass.getuser()}")
    if sock.waitForConnected(400):
        sock.write(json.dumps({"show": True, "background": background}).encode())
        sock.flush()
        sock.waitForBytesWritten(1000)
        sock.disconnectFromServer()
        return 0

    app = Hexora(qapp, background)
    qapp._hexora = app
    return qapp.exec()
