# ============================================================
# Vayli-HUD - glass.py
# GlassCard : fond noir semi-transparent rgba(12,14,22,0.88)
# + contour lumineux degrade cyan #00F0FF -> violet #8A2BE2
# -> magenta #FF36E0, coins arrondis 24px.
# ============================================================
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QBrush
from PySide6.QtWidgets import QWidget

BG = QColor(12, 14, 22, 224)          # 0.88 * 255 = 224
CYAN = QColor("#00F0FF")
VIOLET = QColor("#8A2BE2")
MAGENTA = QColor("#FF36E0")


def border_gradient(width):
    g = QLinearGradient(0, 0, width, 0)
    g.setColorAt(0.0, CYAN)
    g.setColorAt(0.5, VIOLET)
    g.setColorAt(1.0, MAGENTA)
    return g


class GlassCard(QWidget):
    """Widget de base peint comme une carte de verre flottante."""

    def __init__(self, radius=24, parent=None):
        super().__init__(parent)
        self._radius = radius

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5),
                            self._radius, self._radius)
        p.fillPath(path, BG)
        p.setPen(QPen(QBrush(border_gradient(self.width())), 1))
        p.drawPath(path)
        p.end()
