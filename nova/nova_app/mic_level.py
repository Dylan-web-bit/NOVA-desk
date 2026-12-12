# ============================================================
# NOVA - mic_level.py
# Niveau micro temps reel (0..1) pour l'onde sonore.
# Tourne seulement quand le panneau est deploye : en mode
# pilule, aucune capture -> consommation quasi nulle.
# ============================================================
from PySide6.QtCore import QThread, Signal

try:
    import numpy as _np
    import sounddevice as _sd
    AUDIO_OK = True
except Exception:
    AUDIO_OK = False


class MicLevelWorker(QThread):
    level = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        if not AUDIO_OK:
            return
        try:
            def callback(indata, frames, time_info, status):
                self.level.emit(float(_np.abs(indata).max()) / 32768.0)

            with _sd.InputStream(samplerate=16000, channels=1, dtype="int16",
                                 blocksize=512, callback=callback):
                while not self._stop:
                    import time
                    time.sleep(0.05)
        except Exception:
            pass
