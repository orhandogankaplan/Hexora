"""Small widgets: the shortcut recorder, the on-screen pill, chips and a wrapping row."""

from __future__ import annotations

import sys
import time

from PySide6.QtCore import QEasingCurve, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QWidget

from . import widgets as W
from .widgets import c, font, icon_font, kv, timer, va

E = 0xE000


# ====================================================================== shortcut recorder
MOD_NAMES = [("ctrl", "Ctrl"), ("alt", "Alt"), ("shift", "Shift"), ("win", "Win")]


ROWS = {0x02: "1234567890", 0x10: "QWERTYUIOP", 0x1E: "ASDFGHJKL", 0x2C: "ZXCVBNM"}
SCAN_NAMES = {base + i: ch for base, chars in ROWS.items() for i, ch in enumerate(chars)}
SCAN_NAMES.update({0x01: "Esc", 0x39: "Space", 0x1C: "Enter", 0x0F: "Tab", 0x0E: "Backspace",
                   **{0x3B + i: f"F{i + 1}" for i in range(10)}, 0x57: "F11", 0x58: "F12",
                   E | 0x48: "↑", E | 0x50: "↓", E | 0x4B: "←", E | 0x4D: "→", E | 0x47: "Home", E | 0x4F: "End",
                   E | 0x53: "Del", E | 0x52: "Ins", E | 0x49: "PgUp", E | 0x51: "PgDn", 0x29: "`"})


def key_name(scan: int) -> str:
    """The key's name in the current keyboard layout ('Ğ' on Turkish Q)."""
    if sys.platform == "win32" and scan:
        import ctypes
        buf = ctypes.create_unicode_buffer(32)
        n = ctypes.windll.user32.GetKeyNameTextW(((scan & 0xFF) << 16) | ((1 << 24) if scan & E else 0), buf, 32)
        if n == 1:
            return buf.value.upper()
    return SCAN_NAMES.get(scan, "?")


def combo_text(hk: dict) -> str:
    mods = [n for k, n in MOD_NAMES if k in (hk.get("mods") or [])]
    return " + ".join(mods + [key_name(hk.get("scan") or 0)])


class HotkeyButton(QAbstractButton):
    """Shows a shortcut as keycaps; click it, press a new combination, done."""
    recorded = Signal(dict)

    def __init__(self, hk: dict, prompt: str, parent=None):
        super().__init__(parent)
        self.hk = dict(hk)
        self.prompt = prompt
        self.recording = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedHeight(34)
        self.clicked.connect(self._start)
        self._blink = timer(self, 500, self.update)
        self._fit()

    def _fit(self):
        self.setFixedWidth(self._parts_width() + 20)

    def _parts(self) -> list[str]:
        return [self.prompt] if self.recording else combo_text(self.hk).split(" + ")

    def _parts_width(self) -> int:
        f = font(13, 600)
        fm = QFontMetrics(f)
        if self.recording:
            return fm.horizontalAdvance(self.prompt) + 28
        return sum(fm.horizontalAdvance(t) + 22 for t in self._parts()) + 6 * (len(self._parts()) - 1)

    def _start(self):
        self.recording = True
        self.setFocus()
        self._blink.start()
        self._fit()
        self.update()

    def focusOutEvent(self, e):
        self._stop()
        super().focusOutEvent(e)

    def _stop(self):
        self.recording = False
        self._blink.stop()
        self._fit()
        self.update()

    def keyPressEvent(self, e):
        if not self.recording:
            return super().keyPressEvent(e)
        if e.key() == Qt.Key_Escape:
            self._stop()
            return
        if e.key() in (Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta, Qt.Key_AltGr):
            return
        m = e.modifiers()
        mods = [k for k, flag in (("ctrl", Qt.ControlModifier), ("alt", Qt.AltModifier),
                                  ("shift", Qt.ShiftModifier), ("win", Qt.MetaModifier)) if m & flag]
        if not mods:
            return  # a shortcut needs at least one modifier, or plain typing would trigger it
        sc = int(e.nativeScanCode())
        scan = (sc & 0xFF) | (E if sc & 0x100 else 0)
        if not scan:
            return
        self.hk = {"on": self.hk.get("on", True), "mods": mods, "scan": scan}
        self._stop()
        self.recorded.emit(dict(self.hk))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(font(13, 600))
        fm = p.fontMetrics()
        x = 10.0
        if self.recording:
            r = QRectF(1, 1, self.width() - 2, self.height() - 2)
            on = int(time.time() * 2) % 2 == 0
            p.setPen(QPen(c("accent"), 1.5))
            p.setBrush(c("accent_soft"))
            p.drawRoundedRect(r, 6, 6)
            p.setPen(c("accent") if on else c("text"))
            p.drawText(r, kv(Qt.AlignCenter), self.prompt)
            p.end()
            return
        for i, t in enumerate(self._parts()):
            w = fm.horizontalAdvance(t) + 22
            r = QRectF(x, 2, w, self.height() - 4)
            p.setPen(Qt.NoPen)
            p.setBrush(c("stroke2"))
            p.drawRoundedRect(r, 6, 6)
            p.setBrush(c("card2") if W.DARK_MODE else QColor("#ffffff"))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -3), 5, 5)
            p.setPen(c("text"))
            p.drawText(r.adjusted(0, 0, 0, -2), kv(Qt.AlignCenter), t)
            x += w + 6
        p.end()


# ====================================================================== on-screen pill
class Osd(QWidget):
    """A small pill near the bottom of the screen: 'Klak muted' / 'Klak on'."""

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint |
                         Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.text, self.glyph = "", "volume"
        self._k = 0.0
        self._a = va(self, 220, QEasingCurve.OutCubic)
        self._a.valueChanged.connect(self._set_k)
        self._hide = timer(self, 1300, self._out, True)

    def _set_k(self, v):
        self._k = float(v)
        self.setWindowOpacity(self._k)
        self.update()
        if self._k <= 0.001 and self._a.endValue() == 0.0:
            self.hide()

    def flash(self, text: str, glyph: str):
        self.text, self.glyph = text, glyph
        f = font(15, 600)
        w = QFontMetrics(f).horizontalAdvance(text) + 76
        scr = QGuiApplication.primaryScreen().availableGeometry()
        self.setGeometry(scr.center().x() - w // 2, scr.bottom() - 120, w, 52)
        self.show()
        self._a.stop(); self._a.setStartValue(self._k); self._a.setEndValue(1.0); self._a.start()
        self._hide.start()

    def _out(self):
        self._a.stop(); self._a.setStartValue(self._k); self._a.setEndValue(0.0); self._a.start()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1 + (1 - self._k) * 8, -1, -1)
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(QColor(32, 32, 34, 235))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setPen(QColor("#ffffff"))
        p.setFont(icon_font(18))
        p.drawText(QRectF(r.x() + 18, r.y(), 24, r.height()), kv(Qt.AlignCenter), W.G.get(self.glyph, ""))
        p.setFont(font(15, 600))
        p.drawText(QRectF(r.x() + 50, r.y(), r.width() - 60, r.height()), kv(Qt.AlignVCenter | Qt.AlignLeft), self.text)
        p.end()


# ====================================================================== chips (excluded apps)
class Chip(QWidget):
    removed = Signal(str)

    def __init__(self, text: str, parent=None):
        super().__init__(parent)
        self.text = text
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 4, 0)
        lay.setSpacing(2)
        lay.addWidget(W.label(text, 13))
        x = W.Button("", "subtle", "dismiss", height=24)
        x.setFixedWidth(24)
        x.clicked.connect(lambda: self.removed.emit(self.text))
        lay.addWidget(x)
        self.setFixedHeight(32)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(c("stroke2"), 1))
        p.setBrush(c("card2"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 16, 16)
        p.end()


class FlowBox(QWidget):
    """Lays its children out left to right, wrapping to new lines (for chips)."""

    def __init__(self, parent=None, gap: int = 8):
        super().__init__(parent)
        self.gap = gap
        self.items: list[QWidget] = []

    def add(self, w: QWidget):
        w.setParent(self)
        w.show()
        self.items.append(w)
        self._relayout()

    def clear(self):
        for w in self.items:
            w.deleteLater()
        self.items = []
        self._relayout()

    def _relayout(self):
        x = y = 0
        line = 0
        width = max(200, self.width())
        for w in self.items:
            hint = w.sizeHint()
            ww, hh = max(hint.width(), w.minimumWidth()), w.height() or hint.height()
            if x and x + ww > width:
                x, y = 0, y + line + self.gap
                line = 0
            w.setGeometry(x, y, ww, hh)
            x += ww + self.gap
            line = max(line, hh)
        self.setMinimumHeight(y + line if self.items else 0)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._relayout()


