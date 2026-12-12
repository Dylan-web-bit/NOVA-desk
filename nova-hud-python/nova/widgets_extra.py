# ============================================================
# NOVA HUD - widgets_extra.py
# Composants graphiques partages : courbes temps reel.
# ============================================================
from PySide6.QtCore import Qt
from PySide6.QtGui import (QColor, QLinearGradient, QPainter,
                           QPainterPath, QPen)
from PySide6.QtWidgets import QWidget

from nova.theme import ACCENT, BORDER, CARD


class Sparkline(QWidget):
    """Courbe temps reel : historique des dernieres valeurs (0..100)."""

    def __init__(self, color=ACCENT, maximum=60, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(46)
        self._color = QColor(color)
        self._values = []
        self._maximum = maximum

    def add(self, value):
        if value is None:
            value = 0
        self._values.append(max(0.0, min(100.0, float(value))))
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
