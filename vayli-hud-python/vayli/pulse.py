# ============================================================
# Vayli-HUD - pulse.py
# PulseWidget : onde sonore reactive au microphone.
# Le micro est capture avec sounddevice (PortAudio) ; le niveau
# de chaque bloc alimente une file, redessinee a 30 images/s en
# degrade bleu electrique / violet / magenta.
# Sans micro ou sans sounddevice : onde de repos simulee.
# Economie CPU : capture stoppee apres 120 s de silence,
# relancee automatiquement au survol de l'encoche.
# ============================================================
import collections
import math
import time

from PySide6.QtCore import QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QWidget

try:
    import numpy as _np
    import sounddevice as _sd
    AUDIO_OK = True
except Exception:
    AUDIO_OK = False

BARS = 24
SILENCE_STOP = 120  # secondes de silence avant d'arreter le micro


class PulseWidget(QWidget):
    def __init__(self, width=110, height=20, parent=None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self.levels = collections.deque(maxlen=BARS)
        self._stream = None
        self._last_sound = time.time()
        self._phase = 0.0

        if AUDIO_OK:
            self._start_stream()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)  # ~30 images/s

    # ---- capture micro --------------------------------------
    def _start_stream(self):
        if self._stream is not None:
            return
        try:
            def callback(indata, frames, time_info, status):
                level = float(_np.abs(indata).max()) / 32768.0
                self.levels.append(level)
                if level > 0.05:
                    self._last_sound = time.time()

            self._stream = _sd.InputStream(
                samplerate=16000, channels=1, dtype="int16",
                blocksize=512, callback=callback)
            self._stream.start()
        except Exception:
            self._stream = None

    def _stop_stream(self):
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    # Reprise du micro (appelee quand l'encoche se deploie)
    def wake(self):
        self._last_sound = time.time()
        if AUDIO_OK and self._stream is None:
            self._start_stream()

    # ---- dessin ----------------------------------------------
    def _tick(self):
        if self._stream is None:
            # onde de repos simulee quand le micro est coupe
            self._phase += 0.35
            base = 0.10 + 0.08 * math.sin(self._phase)
            self.levels.append(max(0.0, base + 0.03 * math.sin(self._phase * 2.7)))
        elif time.time() - self._last_sound > SILENCE_STOP:
            self._stop_stream()  # economie CPU / batterie
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        lw = w / BARS
        g = QLinearGradient(0, 0, w, 0)
        g.setColorAt(0.0, QColor("#00F0FF"))
        g.setColorAt(0.5, QColor("#8A2BE2"))
        g.setColorAt(1.0, QColor("#FF36E0"))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        levels = list(self.levels)[-BARS:]
        for i in range(BARS):
            lvl = levels[i] if i < len(levels) else 0.05
            bh = max(2.0, lvl * (h - 2))
            p.drawRoundedRect(QRectF(i * lw + 1, (h - bh) / 2, lw - 2, bh), 2, 2)
        p.end()

    def closeEvent(self, event):
        self._stop_stream()
        super().closeEvent(event)
