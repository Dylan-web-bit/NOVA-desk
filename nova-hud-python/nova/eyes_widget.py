# ============================================================
# NOVA HUD - eyes_widget.py
# Encoche fermee : paire d'yeux felins lumineux vert/cyan
# (#38E8B0) qui clignent aleatoirement et pulsent au rythme de
# la voix. pause() / resume() : animations stoppees quand
# l'encoche est reduite -> 0 % de CPU en jeu.
# ============================================================
import math
import random
import time

from PySide6.QtCore import QPointF, QTimer, Qt
from PySide6.QtGui import QColor, QCursor, QPainter, QRadialGradient
from PySide6.QtWidgets import QWidget

from nova.theme import ACCENT


class EyesWidget(QWidget):
    """Yeux felins : pupille en fente verticale, halo de glow."""

    def __init__(self, width=64, height=20, parent=None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self._paused = False
        self._pulse = 0.0        # 0 = repos, 1 = ecoute/parle
        self._target = 0.0
        self._blink = 1.0
        self._blink_start = 0.0
        self._next_blink = time.time() + random.uniform(3.0, 5.0)
        self._phase = 0.0
        self._level = 0.0        # niveau micro instantane

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(30)    # ~30 images/s

    # ---------------- API ----------------
    def set_active(self, on):
        """NOVA ecoute ou parle -> pulsation."""
        self._target = 1.0 if on else 0.0

    def set_level(self, level):
        """Niveau micro temps reel : les yeux s'animent avec la voix."""
        self._level = max(0.0, min(1.0, level))
        if self._level > 0.06:
            self._target = 1.0

    def pause(self):
        self._paused = True
        self._timer.stop()

    def resume(self):
        self._paused = False
        self._timer.start(30)

    # ---------------- animation ----------------
    def _tick(self):
        self._pulse += (self._target - self._pulse) * 0.15
        self._level *= 0.9                       # retombe doucement
        if self._level < 0.05 and self._pulse < 0.03:
            self._target = 0.0
        now = time.time()
        if now >= self._next_blink:
            self._blink_start = now
            self._next_blink = now + random.uniform(3.0, 5.0)
        t = (now - self._blink_start) / 0.22
        self._blink = 1.0 - math.sin(min(1.0, t) * math.pi) if t < 1.0 else 1.0
        self._phase += 0.15
        self.update()

    # ---------------- dessin ----------------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        # suivi doux du curseur
        try:
            delta = QCursor.pos().x() - self.mapToGlobal(self.rect().center()).x()
            offset = max(-2.0, min(2.0, delta / 120.0))
        except Exception:
            offset = 0.0

        eye_w, eye_h = w * 0.26, h * 0.66
        gap = w * 0.16
        cy = h / 2
        positions = [w / 2 - gap - eye_w / 2, w / 2 + gap + eye_w / 2]

        for cx in positions:
            # onde lumineuse (anneaux) quand NOVA est actif
            if self._pulse > 0.05:
                for ring in range(2):
                    r = (0.35 + ((self._phase * 0.5 + ring * 0.5) % 1.0)) * h
                    alpha = int(80 * self._pulse * (1.0 - r / h))
                    if alpha > 4:
                        p.setPen(Qt.NoPen)
                        p.setBrush(QColor(56, 232, 176, alpha))
                        p.drawEllipse(QPointF(cx + offset, cy), r, r * 0.85)

            # oeil felin : ellipse lumineuse, ecrasee au clignement
            level_boost = self._level * 0.5
            eh = max(1.5, eye_h * self._blink * (1.0 + level_boost * 0.3))
            brightness = 1.0 + 0.7 * self._pulse + level_boost
            col = QColor(ACCENT)
            col.setRed(min(255, int(col.red() * brightness)))
            col.setGreen(min(255, int(col.green() * brightness)))
            col.setBlue(min(255, int(col.blue() * brightness)))

            grad = QRadialGradient(QPointF(cx + offset, cy), max(eye_w, eh))
            grad.setColorAt(0.0, QColor(167, 255, 235, 240))   # a7ffeb
            grad.setColorAt(0.55, col)                          # 38E8B0
            grad.setColorAt(1.0, QColor(11, 94, 70, int(150 + 100 * self._pulse)))
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            # inclinaison feline : oeil gauche +8 deg, droit -8 deg
            p.save()
            p.translate(cx + offset, cy)
            p.rotate(8 if cx < w / 2 else -8)
            p.drawEllipse(QPointF(0, 0), eye_w / 2, eh / 2)
            # pupille : fente verticale sombre (feline)
            if self._blink > 0.35:
                p.setBrush(QColor("#03140f"))
                p.drawEllipse(QPointF(offset * 0.6, 0),
                              eye_w * 0.08, eh * 0.42)
            p.restore()
        p.end()
