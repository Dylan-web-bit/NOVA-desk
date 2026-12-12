# ============================================================
# NOVA - eyes.py
# Les yeux de NOVA : deux yeux lumineux cyan/emeraude qui
# clignent doucement, suivent le curseur, et brillent avec une
# onde lumineuse quand NOVA ecoute ou parle.
# ============================================================
import math
import random
import time

from PySide6.QtCore import QPointF, QTimer, Qt
from PySide6.QtGui import QColor, QCursor, QPainter, QRadialGradient
from PySide6.QtWidgets import QWidget

from nova_app.theme import ACCENT


class Eyes(QWidget):
    """Deux yeux expressifs. glow 0..1 : brillance + onde lumineuse."""

    def __init__(self, width=64, height=18, parent=None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self.glow = 0.0            # 0 = repos, 1 = ecoute/parle
        self._target_glow = 0.0
        self._blink = 1.0          # 1 = ouvert, 0 = ferme
        self._blink_start = 0.0
        self._next_blink = time.time() + random.uniform(1.5, 4.0)
        self._phase = 0.0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(30)

    def set_listening(self, on):
        self._target_glow = 1.0 if on else 0.0

    def _tick(self):
        # montee/descente douce de la brillance
        self.glow += (self._target_glow - self.glow) * 0.15
        # clignement periodique : ferme puis rouvre en ~220 ms
        now = time.time()
        if now >= self._next_blink:
            self._blink_start = now
            self._next_blink = now + random.uniform(2.5, 6.0)
        t = (now - self._blink_start) / 0.22
        if t < 1.0:
            self._blink = 1.0 - math.sin(t * math.pi)
        else:
            self._blink = 1.0
        self._phase += 0.15
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        # les yeux suivent doucement le curseur
        try:
            delta = QCursor.pos().x() - self.mapToGlobal(self.rect().center()).x()
            offset = max(-2.0, min(2.0, delta / 120.0))
        except Exception:
            offset = 0.0

        eye_w, eye_h = w * 0.24, h * 0.62
        gap = w * 0.18
        cy = h / 2
        positions = [w / 2 - gap - eye_w / 2, w / 2 + gap + eye_w / 2]

        for cx in positions:
            # onde lumineuse quand NOVA ecoute (cercles qui grandissent)
            if self.glow > 0.05:
                for ring in range(2):
                    r = (0.4 + ((self._phase * 0.5 + ring * 0.5) % 1.0)) * h
                    alpha = int(90 * self.glow * (1.0 - (r / h)))
                    if alpha > 4:
                        p.setPen(Qt.NoPen)
                        p.setBrush(QColor(0, 245, 212, alpha))
                        p.drawEllipse(QPointF(cx + offset, cy), r, r * 0.8)

            # oeil : ellipse lumineuse, ecrasee pendant le clignement
            eh = max(1.5, eye_h * self._blink)
            brightness = 1.0 + 0.8 * self.glow
            col = QColor(ACCENT)
            col.setRed(min(255, int(col.red() * brightness)))
            col.setGreen(min(255, int(col.green() * brightness)))
            col.setBlue(min(255, int(col.blue() * brightness)))

            grad = QRadialGradient(QPointF(cx + offset, cy), max(eye_w, eh))
            grad.setColorAt(0.0, QColor(255, 255, 255, 230))
            grad.setColorAt(0.35, col)
            grad.setColorAt(1.0, QColor(0, 120, 105, int(160 + 90 * self.glow)))
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawEllipse(QPointF(cx + offset, cy), eye_w / 2, eh / 2)

            # pupille : fente verticale sombre (style robot/chat)
            if self._blink > 0.35:
                p.setBrush(QColor("#04110e"))
                p.drawEllipse(QPointF(cx + offset * 1.4, cy),
                              eye_w * 0.10, eh * 0.42)
        p.end()
