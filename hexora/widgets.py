"""Windows 11 style building blocks, painted by hand so they look the same everywhere."""

from __future__ import annotations

import math
import time

from .i18n import tt
from PySide6.QtCore import (Property, QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRect, QRectF, QSize,
                            QTimer, QVariantAnimation, Qt, Signal)
from PySide6.QtGui import (QBrush, QColor, QFont, QFontDatabase, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QIcon)
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget, QGraphicsDropShadowEffect)

# ------------------------------------------------------------------ small Qt helpers
def kv(x) -> int:
    """Qt enum / flags -> int, whichever enum flavour this PySide6 build uses."""
    if isinstance(x, int):
        return x
    v = getattr(x, "value", None)
    return int(v) if v is not None else int(x)


def va(parent, ms: int, curve=None) -> QVariantAnimation:
    a = QVariantAnimation(parent)
    a.setDuration(ms)
    if curve is not None:
        a.setEasingCurve(QEasingCurve(curve))
    return a


def timer(parent, ms: int, fn, single: bool = False) -> QTimer:
    t = QTimer(parent)
    t.setInterval(ms)
    t.setSingleShot(single)
    t.timeout.connect(fn)
    return t


# ------------------------------------------------------------------ palette
DARK = {
    "bg": "#202020", "mica": "#00000000", "card": "#2b2b2b", "card2": "#323232", "hover": "#383838",
    "stroke": "#3a3a3a", "stroke2": "#454545", "text": "#ffffff", "text2": "#c5c5c5", "text3": "#8a8a8a",
    "subtle": "#ffffff0f", "subtle2": "#ffffff15", "green": "#6ccb5f", "red": "#ff99a4", "red_fill": "#c42b1c",
    "orange": "#fce100", "shadow": "#000000",
}
LIGHT = {
    "bg": "#f3f3f3", "mica": "#00000000", "card": "#ffffff", "card2": "#f9f9f9", "hover": "#f0f0f0",
    "stroke": "#e5e5e5", "stroke2": "#d6d6d6", "text": "#1a1a1a", "text2": "#5c5c5c", "text3": "#8f8f8f",
    "subtle": "#0000000a", "subtle2": "#00000012", "green": "#0f7b0f", "red": "#c42b1c", "red_fill": "#c42b1c",
    "orange": "#9d5d00", "shadow": "#000000",
}
P: dict = dict(DARK)
DARK_MODE = True
MICA = False


def set_palette(dark: bool, accent: str, mica: bool) -> None:
    global DARK_MODE, MICA
    DARK_MODE, MICA = dark, mica
    P.clear()
    P.update(DARK if dark else LIGHT)
    acc = QColor(accent)
    # Windows uses a lighter shade of the accent on dark and a darker one on light.
    if dark:
        acc = acc.lighter(165) if acc.lightnessF() < 0.45 else acc.lighter(115) if acc.lightnessF() < 0.6 else acc
    else:
        acc = acc.darker(115) if acc.lightnessF() > 0.5 else acc
    P["accent"] = acc.name()
    P["accent_hover"] = acc.lighter(110).name() if dark else acc.darker(110).name()
    P["on_accent"] = "#000000" if acc.lightnessF() > 0.55 else "#ffffff"
    P["accent_soft"] = QColor(acc.red(), acc.green(), acc.blue(), 40).name(QColor.HexArgb)


def c(name: str, alpha: int | None = None) -> QColor:
    v = P.get(name, name)
    col = QColor(v) if not (isinstance(v, str) and len(v) == 9 and v.startswith("#") and name in ("subtle", "subtle2", "mica")) \
        else QColor(int(v[1:3], 16), int(v[3:5], 16), int(v[5:7], 16), int(v[7:9], 16))
    if alpha is not None:
        col.setAlpha(alpha)
    return col


# ------------------------------------------------------------------ fonts & icons
ICON_FONT = "Segoe Fluent Icons"
G = {  # Segoe Fluent Icons / MDL2 code points
    "home": "", "transfers": "", "send": "", "phone": "", "settings": "",
    "copy": "", "folder": "", "open": "", "delete": "", "add": "", "ring": "",
    "refresh": "", "wifi": "", "link": "", "message": "", "cancel": "",
    "check": "", "power": "", "lock": "", "chevron": "", "globe": "",
    "shield": "", "keyboard": "", "mouse": "", "play": "", "screen": "",
    "clipboard": "", "doc": "", "photo": "", "video": "", "music": "",
    "upload": "", "download": "", "info": "", "chart": "", "moon": "",
    "restart": "", "warning": "", "language": "", "brush": "", "startup": "",
    "github": "", "plug": "", "qr": "", "dismiss": "", "text": "",
    "history": "\ue81c", "app": "\ue71d", "note": "\ue70b", "deck": "\uf0e2",
    "calendar": "\ue787", "speed": "\uec4a", "mic": "\ue720", "chat": "\ue8bd", "bolt": "\ue945", "list": "\ue8fd", "edit": "\ue70f", "delete": "\ue74d",
    "play": "\ue768", "voice": "\ue767", "send": "\ue724", "location": "\ue81d", "person": "\ue77b",
    "mute": "\ue74f", "hide": "\ued1a", "view": "\ue7b3", "corner": "\ue740", "game": "\ue7fc",
    "bulb": "\uea80", "people": "\ue716", "sync": "\ue895", "house": "\ue80f",
    "blocked": "\ue733", "sparkle": "\ue82f", "eye": "\ue7b3", "pause": "\ue769", "table": "\ue80a",
}


def pick_fonts() -> tuple[str, str]:
    fams = set(QFontDatabase.families())
    global ICON_FONT
    ICON_FONT = "Segoe Fluent Icons" if "Segoe Fluent Icons" in fams else "Segoe MDL2 Assets"
    ui = next((f for f in ("Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans") if f in fams), "")
    display = next((f for f in ("Segoe UI Variable Display", "Segoe UI Variable Text", "Segoe UI") if f in fams), ui)
    return ui, display


UI_FONT, DISPLAY_FONT = "Segoe UI", "Segoe UI"


def init_fonts() -> None:
    global UI_FONT, DISPLAY_FONT
    UI_FONT, DISPLAY_FONT = pick_fonts()


def font(size: float, weight: int = 400, display: bool = False) -> QFont:
    f = QFont(DISPLAY_FONT if display else UI_FONT)
    f.setPixelSize(int(round(size)))
    f.setWeight(QFont.Weight(weight))
    return f


def icon_font(size: float) -> QFont:
    f = QFont(ICON_FONT)
    f.setPixelSize(int(size))
    return f


class Glyph(QLabel):
    def __init__(self, name: str, size: int = 16, color: str = "text", parent=None):
        super().__init__(G.get(name, name), parent)
        self._color = color
        self.setFont(icon_font(size))
        self.setFixedSize(size + 8, size + 8)
        self.setAlignment(Qt.AlignCenter)
        self.recolor(color)

    def recolor(self, color: str) -> None:
        self._color = color
        self.setStyleSheet(f"color: {c(color).name(QColor.HexArgb)}; background: transparent;")

    def set_glyph(self, name: str) -> None:
        self.setText(G.get(name, name))


def label(text: str, size: float = 14, weight: int = 400, color: str = "text", display: bool = False,
          wrap: bool = False, parent=None) -> QLabel:
    lb = QLabel(tt(text), parent)
    lb.setFont(font(size, weight, display))
    lb.setStyleSheet(f"color: {c(color).name(QColor.HexArgb)}; background: transparent;")
    lb.setWordWrap(wrap)
    if wrap:
        lb.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
    return lb


def anim(target, prop: bytes, end, ms: int = 250, curve=QEasingCurve.OutCubic, start=None):
    a = QPropertyAnimation(target, prop, target)
    a.setDuration(ms)
    a.setEasingCurve(QEasingCurve(curve))
    if start is not None:
        a.setStartValue(start)
    a.setEndValue(end)
    a.start(QPropertyAnimation.DeleteWhenStopped)
    return a


# ------------------------------------------------------------------ surfaces
class Card(QFrame):
    """Rounded Windows 11 card: one-pixel stroke, subtle fill, optional hover."""

    def __init__(self, parent=None, radius: int = 8, hover: bool = False, fill: str = "card"):
        super().__init__(parent)
        self.radius, self.hoverable, self.fill = radius, hover, fill
        self._hover = 0.0
        self.setAttribute(Qt.WA_StyledBackground, False)
        if hover:
            self.setAttribute(Qt.WA_Hover)
            self.setCursor(Qt.PointingHandCursor)
        self._anim = va(self, 150)
        self._anim.valueChanged.connect(self._set_hover)

    def _set_hover(self, v):
        self._hover = float(v)
        self.update()

    def enterEvent(self, e):
        if self.hoverable:
            self._anim.stop(); self._anim.setStartValue(self._hover); self._anim.setEndValue(1.0); self._anim.start()
        super().enterEvent(e)

    def leaveEvent(self, e):
        if self.hoverable:
            self._anim.stop(); self._anim.setStartValue(self._hover); self._anim.setEndValue(0.0); self._anim.start()
        super().leaveEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        base = c(self.fill)
        if MICA and self.fill in ("card", "card2"):
            base = QColor(255, 255, 255, 13) if DARK_MODE else QColor(255, 255, 255, 180)
        if self._hover:
            h = QColor(255, 255, 255, int(10 * self._hover)) if DARK_MODE else QColor(0, 0, 0, int(6 * self._hover))
            p.setBrush(base); p.setPen(Qt.NoPen); p.drawRoundedRect(r, self.radius, self.radius)
            base = h
        p.setBrush(base)
        p.setPen(QPen(c("stroke") if not MICA else (QColor(255, 255, 255, 20) if DARK_MODE else QColor(0, 0, 0, 18)), 1))
        p.drawRoundedRect(r, self.radius, self.radius)
        p.end()

    def mouseReleaseEvent(self, e):
        if self.hoverable and e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)

    clicked = Signal()


# ------------------------------------------------------------------ buttons
class Button(QPushButton):
    """Standard / accent / subtle button with the Windows 11 press animation (content shrinks a little)."""

    def __init__(self, text: str = "", kind: str = "standard", icon: str | None = None, parent=None, height: int = 32):
        text = tt(text)
        super().__init__(text, parent)
        self.kind, self.glyph = kind, icon
        self._press = 0.0
        self._hover = 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(font(14, 500 if kind == "accent" else 400))
        self.setFixedHeight(height)
        self.setAttribute(Qt.WA_Hover)
        fm = self.fontMetrics()
        w = fm.horizontalAdvance(text) + 26 + (24 if icon else 0)
        self.setMinimumWidth(max(height, w if text else height))
        self._ha = va(self, 120)
        self._ha.valueChanged.connect(lambda v: (setattr(self, "_hover", float(v)), self.update()))
        self._pa = va(self, 90)
        self._pa.valueChanged.connect(lambda v: (setattr(self, "_press", float(v)), self.update()))

    def _go(self, a, end):
        a.stop(); a.setStartValue(self._hover if a is self._ha else self._press); a.setEndValue(end); a.start()

    def enterEvent(self, e): self._go(self._ha, 1.0); super().enterEvent(e)
    def leaveEvent(self, e): self._go(self._ha, 0.0); super().leaveEvent(e)
    def mousePressEvent(self, e): self._go(self._pa, 1.0); super().mousePressEvent(e)
    def mouseReleaseEvent(self, e): self._go(self._pa, 0.0); super().mouseReleaseEvent(e)

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(fm.horizontalAdvance(self.text()) + 26 + (24 if self.glyph else 0), self.height())

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        enabled = self.isEnabled()
        if self.kind == "accent":
            bg = c("accent")
            if self._hover:
                bg = QColor(c("accent_hover")) if self._hover > .5 else bg
            if self._press > .5:
                bg.setAlpha(210)
            fg = c("on_accent")
            pen = Qt.NoPen
        elif self.kind == "danger":
            bg, fg, pen = c("red_fill"), QColor("#ffffff"), Qt.NoPen
            if self._hover > .5:
                bg = bg.lighter(112)
        elif self.kind == "subtle":
            bg = QColor(255, 255, 255, int(14 * self._hover)) if DARK_MODE else QColor(0, 0, 0, int(10 * self._hover))
            fg, pen = c("text"), Qt.NoPen
        else:
            bg = c("card2") if not self._hover else c("hover")
            if MICA:
                bg = QColor(255, 255, 255, 15 + int(6 * self._hover)) if DARK_MODE else QColor(255, 255, 255, 200)
            fg, pen = c("text"), QPen(c("stroke2"), 1)
        if not enabled:
            fg = QColor(fg); fg.setAlpha(110); bg = QColor(bg); bg.setAlpha(bg.alpha() // 2)
        p.setBrush(bg)
        p.setPen(pen)
        p.drawRoundedRect(r, 5, 5)
        if self._press and self.kind not in ("accent", "danger"):
            fg = QColor(fg); fg.setAlpha(int(255 - 90 * self._press))
        p.setPen(fg)
        s = 1 - .03 * self._press
        p.translate(self.width() / 2, self.height() / 2); p.scale(s, s); p.translate(-self.width() / 2, -self.height() / 2)
        text = self.text()
        if not self.glyph and not text and not self.icon().isNull():
            sz = self.iconSize()
            pm = self.icon().pixmap(sz)
            p.drawPixmap(int((self.width() - sz.width()) / 2), int((self.height() - sz.height()) / 2), pm)
            p.end()
            return
        fm = self.fontMetrics()
        tw = fm.horizontalAdvance(text)
        total = tw + (22 if self.glyph and text else 16 if self.glyph else 0)
        x = (self.width() - total) / 2
        if self.glyph:
            p.setFont(icon_font(14))
            p.drawText(QRectF(x, 0, 16, self.height()), kv(Qt.AlignCenter), G.get(self.glyph, self.glyph))
            x += 22
        if text:
            p.setFont(self.font())
            p.drawText(QRectF(x, 0, tw + 2, self.height()), kv(Qt.AlignVCenter | Qt.AlignLeft), text)
        p.end()


class Toggle(QAbstractButton):
    """Windows 11 toggle switch: the knob slides and stretches while pressed."""

    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(40, 20)
        self._pos = 1.0 if checked else 0.0
        self._down = 0.0
        self._a = va(self, 220, QEasingCurve.OutCubic)
        self._a.valueChanged.connect(lambda v: (setattr(self, "_pos", float(v)), self.update()))
        self._d = va(self, 120)
        self._d.valueChanged.connect(lambda v: (setattr(self, "_down", float(v)), self.update()))
        self.toggled.connect(self._animate)

    def _animate(self, on):
        self._a.stop(); self._a.setStartValue(self._pos); self._a.setEndValue(1.0 if on else 0.0); self._a.start()

    def setChecked(self, on):  # programmatic changes jump without animation
        super().setChecked(on)
        self._pos = 1.0 if on else 0.0
        self.update()

    def mousePressEvent(self, e):
        self._d.stop(); self._d.setStartValue(self._down); self._d.setEndValue(1.0); self._d.start()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._d.stop(); self._d.setStartValue(self._down); self._d.setEndValue(0.0); self._d.start()
        super().mouseReleaseEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(.5, .5, self.width() - 1, self.height() - 1)
        on = self._pos
        if on > .5:
            p.setBrush(c("accent")); p.setPen(Qt.NoPen)
        else:
            p.setBrush(Qt.NoBrush); p.setPen(QPen(c("text2"), 1))
        p.drawRoundedRect(r, 10, 10)
        knob_h = 12 + 2 * self._down
        knob_w = knob_h + 5 * self._down
        x = 4 + (self.width() - 8 - knob_w) * on
        p.setPen(Qt.NoPen)
        p.setBrush(c("on_accent") if on > .5 else c("text2"))
        p.drawRoundedRect(QRectF(x, (self.height() - knob_h) / 2, knob_w, knob_h), knob_h / 2, knob_h / 2)
        p.end()


class Segmented(QWidget):
    """A small segmented control (TR | EN, theme)."""
    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]], value: str, parent=None):
        super().__init__(parent)
        options = [(k, tt(t)) for k, t in options]
        self.options, self.value = options, value
        self.setFixedHeight(32)
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(font(13, 500))
        fm = self.fontMetrics()
        self._w = max(fm.horizontalAdvance(t) for _, t in options) + 28
        self.setFixedWidth(self._w * len(options) + 6)
        self._x = self._target_x()
        self._a = va(self, 260, QEasingCurve.OutBack)
        self._a.valueChanged.connect(lambda v: (setattr(self, "_x", float(v)), self.update()))

    def _target_x(self) -> float:
        idx = next((i for i, (k, _) in enumerate(self.options) if k == self.value), 0)
        return 3 + idx * self._w

    def set_value(self, v: str, emit: bool = True):
        if v == self.value:
            return
        self.value = v
        self._a.stop(); self._a.setStartValue(self._x); self._a.setEndValue(self._target_x()); self._a.start()
        if emit:
            self.changed.emit(v)

    def mousePressEvent(self, e):
        idx = int((e.position().x() - 3) // self._w)
        if 0 <= idx < len(self.options):
            self.set_value(self.options[idx][0])

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(c("stroke2"), 1)); p.setBrush(c("card2") if not MICA else QColor(255, 255, 255, 12 if DARK_MODE else 160))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 6, 6)
        p.setPen(Qt.NoPen); p.setBrush(c("accent"))
        p.drawRoundedRect(QRectF(self._x, 3, self._w, self.height() - 6), 4, 4)
        p.setFont(self.font())
        for i, (k, t) in enumerate(self.options):
            rr = QRectF(3 + i * self._w, 0, self._w, self.height())
            inside = abs(self._x - rr.x()) < self._w / 2
            p.setPen(c("on_accent") if inside else c("text"))
            p.drawText(rr, kv(Qt.AlignCenter), t)
        p.end()


# ------------------------------------------------------------------ progress
class ProgressBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(4)
        self._v = 0.0
        self.state = "active"
        self._a = va(self, 260, QEasingCurve.OutCubic)
        self._a.valueChanged.connect(lambda v: (setattr(self, "_v", float(v)), self.update()))

    def set_value(self, v: float, state: str = "active"):
        self.state = state
        v = max(0.0, min(1.0, v))
        self._a.stop(); self._a.setStartValue(self._v); self._a.setEndValue(v); self._a.start()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self.height()
        p.setPen(Qt.NoPen)
        p.setBrush(c("stroke2"))
        p.drawRoundedRect(QRectF(0, h / 2 - .5, self.width(), 1), .5, .5)
        col = c("green") if self.state == "done" else c("red_fill") if self.state == "failed" else c("accent")
        p.setBrush(col)
        p.drawRoundedRect(QRectF(0, 0, max(h, self.width() * self._v), h), h / 2, h / 2)
        p.end()


class PulseDot(QWidget):
    """Green 'online' dot that sends out a soft ring every couple of seconds."""

    def __init__(self, color: str = "green", parent=None, size: int = 18):
        super().__init__(parent)
        self.color = color
        self.setFixedSize(size, size)
        self._t = timer(self, 33, self.update)
        self._t.start()
        self._t0 = time.time()

    def set_color(self, color: str):
        self.color = color
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = c(self.color)
        cx, cy = self.width() / 2, self.height() / 2
        if self.color == "green":
            k = ((time.time() - self._t0) % 2.2) / 2.2
            ring = QColor(col); ring.setAlphaF(.45 * (1 - k))
            p.setPen(Qt.NoPen); p.setBrush(ring)
            r = 4 + (self.width() / 2 - 4) * k
            p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(Qt.NoPen); p.setBrush(col)
        p.drawEllipse(QPointF(cx, cy), 4, 4)
        p.end()


# ------------------------------------------------------------------ QR code
class QrView(QWidget):
    """The pairing QR code. Modules appear in a ripple from the centre whenever the code changes,
    and the corner brackets breathe while no phone is connected."""

    def __init__(self, parent=None, size: int = 232):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.matrix: list[list[bool]] = []
        self._t0 = time.time()
        self.connected = False
        self._ok = 0.0
        self._timer = timer(self, 33, self.update)
        self._timer.start()
        self._oka = va(self, 520, QEasingCurve.OutBack)
        self._oka.valueChanged.connect(lambda v: setattr(self, "_ok", float(v)))

    def set_data(self, text: str):
        try:
            import segno
            qr = segno.make(text, error="m", micro=False)
            self.matrix = [[bool(v) for v in row] for row in qr.matrix]
        except Exception:
            self.matrix = []
        self._t0 = time.time()

    def set_connected(self, on: bool):
        if on == self.connected:
            return
        self.connected = on
        self._oka.stop(); self._oka.setStartValue(self._ok); self._oka.setEndValue(1.0 if on else 0.0); self._oka.start()
        if on:
            QTimer.singleShot(2600, lambda: self.set_connected(False))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        now = time.time() - self._t0
        # white plate so every phone camera reads it, in light and dark mode
        plate = QRectF(12, 12, w - 24, w - 24)
        p.setPen(Qt.NoPen); p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(plate, 10, 10)
        n = len(self.matrix)
        if n:
            # plain square modules on whole pixels, edge to edge, with a 4-module quiet zone:
            # the form every phone camera reads first time, even from a distance or at an angle
            cell = int(plate.width() // (n + 8))
            size = cell * n
            ox = int(plate.x() + (plate.width() - size) / 2)
            oy = int(plate.y() + (plate.height() - size) / 2)
            centre = (n - 1) / 2
            maxd = math.hypot(centre, centre)
            p.setRenderHint(QPainter.Antialiasing, False)
            p.setBrush(QColor("#000000"))
            for y, row in enumerate(self.matrix):
                for x, on in enumerate(row):
                    if not on:
                        continue
                    d = math.hypot(x - centre, y - centre) / maxd
                    if now < d * 0.45 + 0.05:  # the code still draws itself in, from the middle out
                        continue
                    p.drawRect(ox + x * cell, oy + y * cell, cell, cell)
            p.setRenderHint(QPainter.Antialiasing, True)
        # breathing corner brackets
        b = 0.5 + 0.5 * math.sin(time.time() * 2.2)
        inset = 3 + 3 * b
        pen = QPen(c("accent"), 3.2, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen); p.setBrush(Qt.NoBrush)
        L = 26
        for sx, sy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            x = inset if sx == 0 else w - inset
            y = inset if sy == 0 else w - inset
            dx = L if sx == 0 else -L
            dy = L if sy == 0 else -L
            path = QPainterPath(QPointF(x, y + dy))
            path.lineTo(x, y + (8 if sy == 0 else -8))
            path.quadTo(x, y, x + (8 if sx == 0 else -8), y)
            path.lineTo(x + dx, y)
            p.drawPath(path)
        # "connected" badge pops over the code
        if self._ok > 0.01:
            k = self._ok
            p.setPen(Qt.NoPen)
            veil = QColor(c("bg")); veil.setAlphaF(0.82 * min(1, k))
            p.setBrush(veil); p.drawRoundedRect(plate, 14, 14)
            r = 34 * k
            p.setBrush(c("green")); p.drawEllipse(QPointF(w / 2, w / 2), r, r)
            p.setPen(QPen(QColor("#ffffff") if DARK_MODE is False else QColor("#0b2a10"), 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            path = QPainterPath(QPointF(w / 2 - 13 * k, w / 2 + 1 * k))
            path.lineTo(w / 2 - 3 * k, w / 2 + 10 * k)
            path.lineTo(w / 2 + 15 * k, w / 2 - 9 * k)
            p.drawPath(path)
        p.end()


# ------------------------------------------------------------------ navigation
class NavItem(QAbstractButton):
    def __init__(self, key: str, glyph: str, text: str, parent=None):
        super().__init__(parent)
        self.key, self.glyph = key, glyph
        self.setText(tt(text))
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(38)
        self.setAttribute(Qt.WA_Hover)
        self._h = 0.0
        self._a = va(self, 120)
        self._a.valueChanged.connect(lambda v: (setattr(self, "_h", float(v)), self.update()))
        self.badge = 0

    def enterEvent(self, e):
        self._a.stop(); self._a.setStartValue(self._h); self._a.setEndValue(1.0); self._a.start(); super().enterEvent(e)

    def leaveEvent(self, e):
        self._a.stop(); self._a.setStartValue(self._h); self._a.setEndValue(0.0); self._a.start(); super().leaveEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(4, 2, -4, -2)
        alpha = 0
        if self.isChecked():
            alpha = 15 if DARK_MODE else 10
        alpha += int((9 if DARK_MODE else 6) * self._h)
        if alpha:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, alpha) if DARK_MODE else QColor(0, 0, 0, alpha))
            p.drawRoundedRect(r, 5, 5)
        p.setPen(c("text"))
        p.setFont(icon_font(16))
        p.drawText(QRectF(r.x() + 12, r.y(), 20, r.height()), kv(Qt.AlignCenter), G[self.glyph])
        p.setFont(font(14, 600 if self.isChecked() else 400))
        p.drawText(QRectF(r.x() + 44, r.y(), r.width() - 60, r.height()), kv(Qt.AlignVCenter | Qt.AlignLeft), self.text())
        if self.badge:
            p.setPen(Qt.NoPen); p.setBrush(c("accent"))
            p.drawEllipse(QPointF(r.right() - 14, r.center().y()), 4, 4)
        p.end()


class NavPane(QWidget):
    """Left navigation with the Windows 11 selection pill that stretches as it travels."""
    selected = Signal(str)

    def __init__(self, items: list[tuple[str, str, str]], parent=None):
        super().__init__(parent)
        self.setFixedWidth(260)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 4, 8, 12)
        lay.setSpacing(2)
        self.items: dict[str, NavItem] = {}
        self.header = QVBoxLayout()
        self.header.setContentsMargins(8, 0, 8, 14)
        lay.addLayout(self.header)
        for key, glyph, text in items:
            it = NavItem(key, glyph, text, self)
            it.clicked.connect(lambda _=False, k=key: self.select(k))
            self.items[key] = it
            if key == "settings":
                lay.addStretch(1)
            lay.addWidget(it)
        self.current = None
        self._top, self._bot = 0.0, 0.0
        self._ta = va(self, 200, QEasingCurve.OutCubic)
        self._ba = va(self, 200, QEasingCurve.OutCubic)
        self._ta.valueChanged.connect(lambda v: (setattr(self, "_top", float(v or 0)), self.update()))
        self._ba.valueChanged.connect(lambda v: (setattr(self, "_bot", float(v or 0)), self.update()))

    def _bar(self, key) -> tuple[float, float]:
        it = self.items[key]
        g = it.geometry()
        cy = g.center().y()
        return cy - 8, cy + 8

    def select(self, key: str, emit: bool = True):
        if key not in self.items:
            return
        for k, it in self.items.items():
            it.setChecked(k == key)
        top, bot = self._bar(key)
        if self.current is None or not self.isVisible():
            self._top, self._bot = top, bot
        else:
            # the leading edge moves first, the trailing edge follows: the pill stretches
            going_down = top > self._top
            lead, trail = (self._ba, self._ta) if going_down else (self._ta, self._ba)
            lead.setDuration(170); trail.setDuration(300)
            for a, start, end in ((self._ta, self._top, top), (self._ba, self._bot, bot)):
                a.stop(); a.setStartValue(start); a.setEndValue(end)
            lead.start(); QTimer.singleShot(60, trail.start)
        self.current = key
        self.update()
        if emit:
            self.selected.emit(key)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.current:
            QTimer.singleShot(0, lambda: self._snap())

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self._snap)

    def _snap(self):
        try:
            if self.current:
                self._top, self._bot = self._bar(self.current)
                self.update()
        except RuntimeError:  # the pane was replaced (language / theme change) before this ran
            pass

    def paintEvent(self, e):
        if not self.current:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen); p.setBrush(c("accent"))
        x = self.items[self.current].geometry().x() + 4
        p.drawRoundedRect(QRectF(x, self._top, 3, max(3, self._bot - self._top)), 1.5, 1.5)
        p.end()

    def paint_over(self):
        self.update()


# ------------------------------------------------------------------ page stack with entrance motion
class PageStack(QWidget):
    """Shows one page at a time; a new page slides up into place (Windows 11 page transition)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pages: dict[str, QWidget] = {}
        self.current: str | None = None
        self._anim = None

    def add(self, key: str, w: QWidget):
        w.setParent(self)
        w.hide()
        self.pages[key] = w

    def show_page(self, key: str):
        if key == self.current or key not in self.pages:
            return
        old = self.pages.get(self.current) if self.current else None
        new = self.pages[key]
        self.current = key
        if old:
            old.hide()
        new.setGeometry(0, 28, self.width(), self.height())
        new.show()
        new.raise_()
        self._anim = anim(new, b"pos", QPoint(0, 0), 330, QEasingCurve.OutCubic, QPoint(0, 28))

    def resizeEvent(self, e):
        for w in self.pages.values():
            if w.isVisible():
                w.setGeometry(0, 0, self.width(), self.height())
            else:
                w.resize(self.size())


# ------------------------------------------------------------------ toast
class Toast(QFrame):
    """A small card that slides up from the bottom of the window, with optional action buttons."""

    def __init__(self, host: QWidget, text: str, glyph: str = "check", actions=(), ms: int = 3600,
                 tone: str = "accent"):
        super().__init__(host)
        text = tt(text)
        self.setAttribute(Qt.WA_StyledBackground, False)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 10, 10)
        lay.setSpacing(10)
        g = Glyph(glyph, 16, tone)
        lay.addWidget(g)
        lb = label(text, 14, 500)
        lb.setMaximumWidth(420)
        lay.addWidget(lb, 1)
        for text_, fn in actions:
            b = Button(text_, "subtle", height=28)
            b.clicked.connect(lambda _=False, f=fn: (f(), self.dismiss()))
            lay.addWidget(b)
        close = Button("", "subtle", "dismiss", height=28)
        close.setFixedWidth(28)
        close.clicked.connect(self.dismiss)
        lay.addWidget(close)
        sh = QGraphicsDropShadowEffect(self)
        sh.setBlurRadius(32); sh.setOffset(0, 8); sh.setColor(QColor(0, 0, 0, 110))
        self.setGraphicsEffect(sh)
        self.adjustSize()
        self.host = host
        self._timer = timer(self, ms, self.dismiss, True)
        self._timer.start()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(c("card2") if DARK_MODE else QColor("#ffffff"))
        p.setPen(QPen(c("stroke2"), 1))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 8, 8)
        p.end()

    def enterEvent(self, e):
        self._timer.stop(); super().enterEvent(e)

    def leaveEvent(self, e):
        self._timer.start(1800); super().leaveEvent(e)

    def dismiss(self):
        if getattr(self, "_gone", False):
            return
        self._gone = True
        a = anim(self, b"pos", QPoint(self.x(), self.host.height() + 10), 220, QEasingCurve.InCubic)
        a.finished.connect(self.deleteLater)
        if hasattr(self.host, "_toasts") and self in self.host._toasts:
            self.host._toasts.remove(self)
            restack(self.host)


def show_toast(host: QWidget, text: str, glyph: str = "check", actions=(), ms: int = 3600, tone: str = "accent"):
    t = Toast(host, text, glyph, actions, ms, tone)
    if not hasattr(host, "_toasts"):
        host._toasts = []
    host._toasts.insert(0, t)
    while len(host._toasts) > 3:
        host._toasts[-1].dismiss()
    t.move((host.width() - t.width()) // 2, host.height() + 10)
    t.show()
    t.raise_()
    restack(host)
    return t


def restack(host: QWidget):
    y = host.height() - 24
    for t in list(getattr(host, "_toasts", [])):
        y -= t.height()
        anim(t, b"pos", QPoint((host.width() - t.width()) // 2, y), 380, QEasingCurve.OutBack)
        y -= 8


# ------------------------------------------------------------------ app icon
def app_icon_pixmap(size: int, accent: str = "#ffffff") -> QPixmap:
    """Hexora's mark: a dark hexagon (the 'hex' in the name) holding a short level meter."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    k = size / 64
    hexagon = QPainterPath()
    for i in range(6):   # pointy-top hexagon, corners slightly rounded by the pen
        a = math.radians(60 * i - 90)
        pt = QPointF(32 * k + 29 * k * math.cos(a), 32 * k + 29 * k * math.sin(a))
        hexagon.moveTo(pt) if i == 0 else hexagon.lineTo(pt)
    hexagon.closeSubpath()
    p.setPen(QPen(QColor("#1c1c1e"), 5 * k, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(QColor("#1c1c1e"))
    p.drawPath(hexagon)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ffffff"))
    for x, h in ((19, 9), (25.5, 19), (32, 30), (38.5, 19), (45, 9)):
        p.drawRoundedRect(QRectF((x - 2.3) * k, (32 - h / 2) * k, 4.6 * k, h * k), 2.3 * k, 2.3 * k)
    p.end()
    return pm


def app_icon(accent: str = "#6366f1") -> QIcon:
    ic = QIcon()
    for s in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        ic.addPixmap(app_icon_pixmap(s, accent))
    return ic
