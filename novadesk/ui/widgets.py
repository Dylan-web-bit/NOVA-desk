from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QPainter, QPen, QPainterPath
from PySide6.QtWidgets import QProgressBar, QVBoxLayout, QWidget, QLabel


class LabeledBar(QWidget):
    """Ligne d'indicateur : libelle, barre de progression, valeur."""

    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        self.label = QLabel(label)
        self.label.setObjectName("Muted")
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.value = QLabel("-")
        self.value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row = QWidget()
        row_lay = QVBoxLayout(row)
        row_lay.setContentsMargins(0, 0, 0, 0)
        row_lay.addWidget(self.label)
        row_lay.addWidget(self.value)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)
        lay.addWidget(row)
        lay.addWidget(self.bar)

    def set_percent(self, pct: float, text: str = None):
        pct = max(0, min(100, pct or 0))
        self.bar.setValue(int(pct))
        self.value.setText(text if text else f"{pct:.0f} %")


class Sparkline(QWidget):
    """Mini-graphe fluide (historique d'une mesure)."""

    def __init__(self, color="#7c6cff", maximum=100.0, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(56)
        self._data = []
        self._color = QColor(color)
        self._maximum = maximum

    def set_data(self, data, maximum=None):
        self._data = list(data)[-120:]
        if maximum is not None:
            self._maximum = maximum
        self.update()

    def paintEvent(self, event):
        if not self._data:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        peak = max(self._maximum, max(self._data) * 1.1, 1e-9)
        step = w / max(1, len(self._data) - 1)
        path = QPainterPath()
        for i, v in enumerate(self._data):
            x, y = i * step, h - (v / peak) * (h - 4) - 2
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        pen = QPen(self._color, 2)
        painter.setPen(pen)
        painter.drawPath(path)
        fill = QPainterPath(path)
        fill.lineTo(w, h)
        fill.lineTo(0, h)
        fill.closeSubpath()
        color = QColor(self._color)
        color.setAlpha(36)
        painter.fillPath(fill, color)
        painter.end()


class Eyes(QWidget):
    """Deux petits yeux dont les pupilles suivent le curseur (style Vayli)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(44, 16)
        self._timer = QTimer(self)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self.update)
        self._timer.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        cursor = QCursor.pos()
        for cx in (12, 32):
            cy = self.height() / 2.0
            center_global = self.mapToGlobal(QPointF(cx, cy).toPoint())
            dx = cursor.x() - center_global.x()
            dy = cursor.y() - center_global.y()
            norm = max(1.0, (dx * dx + dy * dy) ** 0.5)
            px = dx / norm * 2.2
            py = dy / norm * 2.2
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#e9e9f0"))
            painter.drawEllipse(QPointF(cx, cy), 5.2, 5.2)
            painter.setBrush(QColor("#111118"))
            painter.drawEllipse(QPointF(cx + px, cy + py), 2.4, 2.4)
        painter.end()
