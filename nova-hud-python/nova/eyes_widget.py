# ============================================================
# NOVA HUD - eyes_widget.py
# Yeux "bleu neon" de la maquette Desktop Island : ellipses
# 13x11 en degrade radial (#E0F2FE -> #38BDF8 -> #0284C7),
# pupille 3x7 #031525, double glow bleu, clignement 130 ms
# toutes les 2,6 a 6,1 s (seulement encoche fermee).
# pause() / resume() : 0 % CPU quand replie.
# ============================================================
import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget


class EyesWidget(QWidget):
    """Paire d'yeux ronds bleu neon : glow + clignement."""

    def __init__(self, width=40, height=13, parent=None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self._paused = False
        self._level = 0.0            # niveau micro temps reel
        self._blink = 1.0            # 1 = ouvert, 0.1 = ferme
        self._blink_start = 0.0
        self._next_blink = time.time() + random.uniform(2.6, 6.1)
        self._phase = 0.0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(30)

    # ---------------- API ----------------
    def set_active(self, on):
        pass  # les yeux pulsent via set_level (micro)

    def set_level(self, level):
        self._level = max(0.0, min(1.0, level))

    def pause(self):
        self._paused = True
        self._timer.stop()

    def resume(self):
        self._paused = False
        self._timer.start(30)

    # ---------------- animation ----------------
    def _tick(self):
        self._level *= 0.9
        now = time.time()
        if now >= self._next_blink:
            self._blink_start = now
            self._next_blink = now + random.uniform(2.6, 6.1)
        # clignement 130 ms vers scaleY(0.1)
        t = (now - self._blink_start) / 0.13
        if t < 1.0:
            k = math.sin(t * math.pi)
            self._blink = 1.0 - 0.9 * k
        else:
            self._blink = 1.0
        self._phase += 0.12
        self.update()

    # ---------------- dessin ----------------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        eye_w = 13.0 * (h / 13.0) if h < 13 else 13.0
        eye_h = 11.0 * (h / 13.0) if h < 13 else 11.0
        scale = h / 13.0
        eye_w, eye_h = 13.0 * scale, 11.0 * scale
        gap = 10.0 * scale
        cy = h / 2.0
        xs = [w / 2.0 - gap / 2.0 - eye_w / 2.0,
              w / 2.0 + gap / 2.0 + eye_w / 2.0]

        for cx in xs:
            # glow exterieur (pulse avec la voix)
            boost = self._level
            halo = QRadialGradient(QPointF(cx, cy), eye_w * 2.2)
            halo.setColorAt(0.0, QColor(56, 189, 248, int(90 + 120 * boost)))
            halo.setColorAt(0.55, QColor(56, 189, 248, int(55 + 80 * boost)))
            halo.setColorAt(1.0, QColor(56, 189, 248, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(cx, cy), eye_w * 1.6, eye_h * 1.9)

            # oeil : ellipse en degrade radial
            eh = max(2.0, eye_h * self._blink)
            grad = QRadialGradient(QPointF(cx, cy - eh * 0.05),
                                   max(eye_w, eh))
            grad.setColorAt(0.08, QColor("#E0F2FE"))
            grad.setColorAt(0.55, QColor("#38BDF8"))
            grad.setColorAt(1.0, QColor("#0284C7"))
            p.setBrush(grad)
            p.drawEllipse(QPointF(cx, cy), eye_w / 2.0, eh / 2.0)

            # pupille verticale sombre
            if self._blink > 0.5:
                pw, ph = 3.0 * scale, 7.0 * scale * self._blink
                p.setBrush(QColor("#031525"))
                p.drawRoundedRect(QRectF(cx - pw / 2.0, cy - ph / 2.0,
                                         pw, ph), pw / 2.0, pw / 2.0)
        p.end()


class NovaLogo(QWidget):
    """Badge du header : cadre 24x16 avec 2 points bleus lumineux."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(24, 16)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(56, 189, 248, 77), 1))
        p.setBrush(QColor("#141923"))
        p.drawRoundedRect(QRectF(0.5, 0.5, 23, 15), 4, 4)
        p.setPen(Qt.NoPen)
        for x in (8.0, 16.0):
            halo = QRadialGradient(QPointF(x, 8), 6)
            halo.setColorAt(0.0, QColor(56, 189, 248, 200))
            halo.setColorAt(1.0, QColor(56, 189, 248, 0))
            p.setBrush(halo)
            p.drawEllipse(QPointF(x, 8), 3.5, 3.5)
            p.setBrush(QColor("#38BDF8"))
            p.drawEllipse(QPointF(x, 8), 1.5, 1.5)
        p.end()
