# ============================================================
# NOVA HUD - eyes_widget.py
# Yeux retro "noir & bleu" de la maquette : rectangles
# arrondis en degrade vertical #E0F2FE -> #38BDF8 -> #0284C7,
# pupilles sombres #05070C, glow bleu pulsant, clignement
# toutes les ~4,6 s (plus rapide quand NOVA ecoute).
# pause() / resume() : animation stoppee quand l'encoche est
# reduite -> 0 % de CPU en jeu.
# ============================================================
import math
import random
import time

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QLinearGradient, QPainter, QPainterPath,
                           QRadialGradient)
from PySide6.QtWidgets import QWidget

# geometrie du SVG de la maquette (viewBox 64 x 24)
EYE_W, EYE_H, EYE_R = 11.0, 16.0, 5.5
PUP_W, PUP_H = 2.6, 9.0
EYE_XS = (11.0, 42.0)
PUP_XS = (15.2, 46.2)
GRAD_TOP = QColor("#E0F2FE")
GRAD_MID = QColor("#38BDF8")
GRAD_BOT = QColor("#0284C7")
PUPIL = QColor("#05070C")


class EyesWidget(QWidget):
    """Paire d'yeux retro bleus : clignement + glow, mode ecoute."""

    def __init__(self, width=30, height=14, parent=None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self._paused = False
        self._active = False          # NOVA ecoute / parle
        self._level = 0.0             # niveau micro instantane
        self._blink = 1.0
        self._blink_start = 0.0
        self._next_blink = time.time() + random.uniform(3.0, 5.0)
        self._phase = 0.0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(30)

    # ---------------- API ----------------
    def set_active(self, on):
        self._active = bool(on)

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
            interval = 3.1 if (self._active or self._level > 0.06) else 4.6
            self._next_blink = now + random.uniform(interval, interval + 1.6)
        t = (now - self._blink_start) / 0.24
        self._blink = 1.0 - math.sin(min(1.0, t) * math.pi) if t < 1.0 else 1.0
        self._blink = max(0.08, self._blink)
        self._phase += 0.11
        self.update()

    # ---------------- dessin ----------------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        sx, sy = w / 64.0, h / 24.0

        # glow bleu pulsant (plus rapide en ecoute)
        glow_speed = 0.9 if (self._active or self._level > 0.06) else 2.8
        glow = 0.5 + 0.5 * math.sin(self._phase * math.pi * 2.0 / glow_speed
                                    * 2.8)
        glow_alpha = int(60 + 90 * glow + 60 * self._level)

        for eye_x, pup_x in zip(EYE_XS, PUP_XS):
            # halo
            halo = QRadialGradient(eye_x * sx + EYE_W * sx / 2.0,
                                   h / 2.0, EYE_H * sy * 2.2)
            halo.setColorAt(0.0, QColor(56, 189, 248, glow_alpha))
            halo.setColorAt(1.0, QColor(56, 189, 248, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QRectF(eye_x * sx - EYE_W * sx * 0.9,
                                 h / 2.0 - EYE_H * sy * 1.1,
                                 EYE_W * sx * 2.8, EYE_H * sy * 2.2))

            # oeil : rectangle arrondi, ecrase au clignement
            eh = EYE_H * sy * self._blink
            eye_rect = QRectF(eye_x * sx, h / 2.0 - eh / 2.0,
                              EYE_W * sx, eh)
            grad = QLinearGradient(eye_rect.topLeft(), eye_rect.bottomLeft())
            grad.setColorAt(0.0, GRAD_TOP)
            grad.setColorAt(0.5, GRAD_MID)
            grad.setColorAt(1.0, GRAD_BOT)
            p.setBrush(grad)
            path = QPainterPath()
            path.addRoundedRect(eye_rect, EYE_R * sx, EYE_R * sx)
            p.drawPath(path)

            # pupille sombre
            if self._blink > 0.4:
                ph = PUP_H * sy * self._blink
                p.setBrush(PUPIL)
                pup = QRectF(pup_x * sx, h / 2.0 - ph / 2.0,
                             PUP_W * sx, ph)
                ppath = QPainterPath()
                ppath.addRoundedRect(pup, PUP_W * sx / 2.0, PUP_W * sx / 2.0)
                p.drawPath(ppath)
        p.end()


class RetroLogo(QWidget):
    """Mini logo du header : 2 yeux bleus #38BDF8 dans un cadre 28x28."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(28, 28)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#141418"))
        p.drawRoundedRect(QRectF(0.5, 0.5, 27, 27), 9, 9)
        # viewBox 28x14 : yeux 6x10 rx3 aux x=5 et x=17 -> rendu 16x12 centre
        ox, oy = 6.0, 8.0
        for x in (5.0, 17.0):
            rect = QRectF(ox + x * (16.0 / 28.0), oy, 6.0 * (16.0 / 28.0), 10.0)
            path = QPainterPath()
            path.addRoundedRect(rect, 3.0, 3.0)
            p.setBrush(QColor("#38BDF8"))
            p.drawPath(path)
        p.end()
