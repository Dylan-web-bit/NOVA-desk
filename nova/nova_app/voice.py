# ============================================================
# NOVA - voice.py
# Dictee + commandes vocales (thread separe, UI jamais bloquee).
# Transcription : SpeechRecognition (service Google, fr-FR,
# gratuit, necessite Internet). Enregistrement : sounddevice.
#
# => PERSONNALISE TES COMMANDES dans handle_command() et APPS !
# ============================================================
import datetime
import os
import subprocess
import sys
import time
import webbrowser

from PySide6.QtCore import QThread, Signal

# Nom vocal -> executable Windows. Ajoute les tiens !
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


def handle_command(text):
    """Traite une commande tapee ou dictee. Renvoie la reponse."""
    t = (text or "").lower().strip()
    if not t:
        return ""
    if t.startswith("ouvre "):
        return open_app(t[6:].strip())
    if t.startswith("cherche "):
        webbrowser.open("https://www.google.com/search?q=" +
                        t[8:].strip().replace(" ", "+"))
        return "Recherche lancee."
    if "heure" in t:
        return "Il est " + datetime.datetime.now().strftime("%H:%M") + "."
    if "date" in t:
        return "Nous sommes le " + datetime.date.today().strftime("%d/%m/%Y") + "."
    return "Commande inconnue : " + text


class VoiceWorker(QThread):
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
