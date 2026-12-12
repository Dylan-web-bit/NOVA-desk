# ============================================================
# NOVA HUD - voice.py
# Assistant vocal fr-FR + onde sonore reactive (30 FPS).
# - VoiceWorker : enregistre une phrase, transcrit (Google,
#   gratuit, Internet requis), tourne dans un QThread.
# - MicLevelWorker : niveau micro continu pour l'onde et les
#   yeux ; AUTO-EXTINCTION apres 120 s de silence -> 0 % CPU.
# - WaveWidget : onde cyan/emeraude 30 FPS (paintEvent).
# - handle_command : commandes personnalisables (apps, budget,
#   medias, heure, recherche web).
# ============================================================
import datetime
import os
import subprocess
import sys
import time
import webbrowser

from PySide6.QtCore import QRectF, QTimer, Qt, QThread, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QWidget

SILENCE_STOP = 120  # secondes de silence avant extinction du micro

# Nom vocal -> executable Windows. PERSONNALISE ICI !
APPS = {
    "calculatrice": "calc.exe",
    "bloc-notes": "notepad.exe",
    "paint": "mspaint.exe",
    "explorateur": "explorer.exe",
    "chrome": "chrome.exe",
    "spotify": "spotify.exe",
}


def open_app(name):
    target = APPS.get(name.lower(), name)
    try:
        if sys.platform == "win32":
            os.startfile(target)  # noqa: S606
        else:
            subprocess.Popen(["xdg-open", target],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return "Ouverture de " + name + "..."
    except Exception as exc:
        return "Impossible d'ouvrir " + name + " : " + str(exc)


def handle_command(text, budget_manager=None, media=None):
    """Traite une commande tapee ou dictee. Renvoie la reponse.

    Ajoute tes regles ici. budget_manager : BudgetManager pour
    "quel est mon budget restant" ; media : MediaWorker pour
    "mets pause", "suivant", "precedent", "monte le volume".
    """
    t = (text or "").lower().strip()
    if not t:
        return ""

    # --- medias ---
    if media is not None:
        if "pause" in t or "lecture" in t:
            media.toggle_play()
            return "Lecture / pause."
        if "suivant" in t:
            media.next_track()
            return "Piste suivante."
        if "precedent" in t or "précédent" in t:
            media.prev_track()
            return "Piste precedente."
        if "monte le volume" in t:
            media.volume_up()
            return "Volume +."
        if "baisse le volume" in t:
            media.volume_down()
            return "Volume -."

    # --- budget ---
    if budget_manager is not None and "budget" in t:
        return budget_manager.summary()

    # --- applications ---
    if t.startswith("ouvre "):
        return open_app(t[6:].strip())

    # --- recherche web ---
    if t.startswith("cherche "):
        webbrowser.open("https://www.google.com/search?q=" +
                        t[8:].strip().replace(" ", "+"))
        return "Recherche lancee."

    # --- infos ---
    if "heure" in t:
        return "Il est " + datetime.datetime.now().strftime("%H:%M") + "."
    if "date" in t:
        return "Nous sommes le " + datetime.date.today().strftime("%d/%m/%Y") + "."

    return "Commande inconnue : " + text


class VoiceWorker(QThread):
    """Enregistre une phrase puis la transcrit (thread separe)."""

    transcript = Signal(str)
    failed = Signal(str)

    SAMPLE_RATE = 16000
    MAX_SECONDS = 8
    SPEECH_LEVEL = 0.02
    SILENCE_SECONDS = 0.8

    def run(self):
        try:
            import numpy as np
            import sounddevice as sd
        except Exception:
            self.failed.emit("Installe : pip install sounddevice numpy")
            return
        try:
            chunks = []
            state = {"got_speech": False, "silence": 0.0}

            def callback(indata, frames, time_info, status):
                level = float(np.abs(indata).mean()) / 32768.0
                chunks.append((level, indata.copy()))
                if level > self.SPEECH_LEVEL:
                    state["got_speech"] = True
                    state["silence"] = 0.0
                elif state["got_speech"]:
                    state["silence"] += frames / float(self.SAMPLE_RATE)

            with sd.InputStream(samplerate=self.SAMPLE_RATE, channels=1,
                                dtype="int16", blocksize=1600, callback=callback):
                deadline = time.time() + self.MAX_SECONDS
                while time.time() < deadline:
                    if state["got_speech"] and state["silence"] > self.SILENCE_SECONDS:
                        break
                    time.sleep(0.05)
            if not state["got_speech"]:
                self.failed.emit("Je n'ai rien entendu. Reessaie.")
                return
            self._recognize([c[1] for c in chunks])
        except Exception as exc:
            self.failed.emit("Micro indisponible : " + str(exc))

    def _recognize(self, chunks):
        try:
            import speech_recognition as sr
        except Exception:
            self.failed.emit("Installe : pip install SpeechRecognition")
            return
        audio_bytes = b"".join(c.tobytes() for c in chunks)
        audio = sr.AudioData(audio_bytes, self.SAMPLE_RATE, 2)
        recognizer = sr.Recognizer()
        try:
            text = recognizer.recognize_google(audio, language="fr-FR")
            self.transcript.emit(text)
        except sr.UnknownValueError:
            self.failed.emit("Parole non comprise.")
        except Exception as exc:
            self.failed.emit("Transcription impossible (Internet ?) : " + str(exc))


class MicLevelWorker(QThread):
    """Niveau micro continu (0..1) a 30 FPS.
    Auto-extinction : apres 120 s de silence le flux est ferme
    (0 % CPU). wake() le relance automatiquement."""

    level = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop = False
        self._stream = None
        self._last_sound = time.time()

    def stop(self):
        self._stop = True

    def wake(self):
        self._last_sound = time.time()

    def run(self):
        try:
            import numpy as np
            import sounddevice as sd
        except Exception:
            return
        try:
            def callback(indata, frames, time_info, status):
                lvl = float(np.abs(indata).max()) / 32768.0
                self.level.emit(lvl)
                if lvl > 0.05:
                    self._last_sound = time.time()

            while not self._stop:
                if self._stream is None:
                    try:
                        self._stream = sd.InputStream(
                            samplerate=16000, channels=1, dtype="int16",
                            blocksize=512, callback=callback)
                        self._stream.start()
                    except Exception:
                        time.sleep(1.0)
                        continue
                if time.time() - self._last_sound > SILENCE_STOP:
                    self._close_stream()
                time.sleep(0.05)
        except Exception:
            pass
        finally:
            self._close_stream()

    def _close_stream(self):
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None


class WaveWidget(QWidget):
    """Onde sonore de la maquette Desktop Island :
    38 barres de 2,5px, degrade vertical #38BDF8 -> #38E8B0
    par barre, amplitude = sin(phase + i*0.35) * distance au
    centre * h*0.75 + 3 ; phase += 0.14 a chaque frame (30 FPS).
    Micro coupe = barres plates de 3px."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(36)
        self._level = 0.0
        self._phase = 0.0
        self._mic_active = True
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    # ---------------- API ----------------
    def pause(self):
        self._timer.stop()

    def resume(self):
        if not self._timer.isActive():
            self._timer.start(33)

    def set_level(self, level):
        self._level = max(0.0, min(1.0, float(level)))

    def set_rest_style(self, mic_active=True):
        self._mic_active = bool(mic_active)

    # ---------------- rendu ----------------
    def _tick(self):
        self._phase += 0.14
        self.update()

    def paintEvent(self, event):
        import math
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor(0, 0, 0, 0))
        bars = 38
        bar_width = 2.5
        if w > bars * bar_width:
            gap = (w - bars * bar_width) / (bars + 1.0)
        else:
            gap = 0.5
        p.setPen(Qt.NoPen)
        for i in range(bars):
            dist_center = 1 - abs(i - bars / 2.0) / (bars / 2.0)
            if self._mic_active:
                amp = (math.sin(self._phase + i * 0.35) * 0.5 + 0.5)                     * dist_center * (h * 0.75) + 3
            else:
                amp = 3.0
            amp = max(3.0, min(amp, h - 2))
            x = gap + i * (bar_width + gap)
            y = (h - amp) / 2.0
            grad = QLinearGradient(0, y, 0, y + amp)
            grad.setColorAt(0.0, QColor("#38BDF8"))
            grad.setColorAt(1.0, QColor("#38E8B0"))
            p.setBrush(grad)
            p.drawRoundedRect(QRectF(x, y, bar_width, amp), 2, 2)
        p.end()
