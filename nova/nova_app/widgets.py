# ============================================================
# NOVA - widgets.py
# Petits widgets graphiques reutilisables : Sparkline (courbe),
# Card (carte sombre arrondie), PulseBar (onde du micro).
# ============================================================
from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QWidget

from nova_app.theme import ACCENT, BORDER, CARD, ORANGE


class Card(QFrame):
    """Carte sombre arrondie #121215 avec bordure fine #222226."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")


class Sparkline(QWidget):
    """Courbe temps reel (historique de valeurs 0..100)."""

    def __init__(self, color=ACCENT, maximum=60, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(46)
        self._color = QColor(color)
        self._values = []
        self._maximum = maximum

    def add(self, value):
        self._values.append(value)
        if len(self._values) > self._maximum:
            self._values = self._values[-self._maximum:]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(CARD))
        w, h = self.width(), self.height()
        if len(self._values) < 2:
            p.setPen(QPen(QColor(BORDER), 1))
            p.drawLine(0, h // 2, w, h // 2)
            p.end()
            return
        step = w / float(self._maximum - 1)
        start = self._maximum - len(self._values)
        path = QPainterPath()
        for i, v in enumerate(self._values):
            x = (start + i) * step
            y = h - 3 - (v / 100.0) * (h - 8)
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        # remplissage doux sous la courbe
        fill = QPainterPath(path)
        fill.lineTo(w, h)
        fill.lineTo(start * step, h)
        fill.closeSubpath()
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor(self._color.red(), self._color.green(),
                                    self._color.blue(), 70))
        grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawPath(fill)
        p.setPen(QPen(self._color, 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.end()


class PulseBar(QWidget):
    """Onde sonore du micro : barres reactives cyan -> magenta."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(56)
        self._levels = []

    def set_level(self, level):
        self._levels.append(level)
        if len(self._levels) > 40:
            self._levels = self._levels[-40:]
        self.update()

    def paintEvent(self, event):
        import math
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        bars = 32
        bw = w / bars
        grad = QLinearGradient(0, 0, w, 0)
        grad.setColorAt(0.0, QColor("#00F5D4"))
        grad.setColorAt(1.0, QColor("#8A7BFF"))
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        levels = list(self._levels)[-bars:]
        for i in range(bars):
            lvl = levels[i] if i < len(levels) else 0.0
            bh = max(2.0, min(1.0, lvl) * (h - 4))
            p.drawRoundedRect(QRectF(i * bw + 1, (h - bh) / 2, bw - 2, bh), 2, 2)
        p.end()
