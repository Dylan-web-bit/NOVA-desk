# ============================================================
# Vayli-HUD - voice.py
# Dictee + commandes vocales.
# Enregistrement : sounddevice (deja utilise pour l'onde).
# Transcription : SpeechRecognition (service Google, fr-FR,
# gratuit, necessite Internet). Tout tourne dans un QThread :
# l'interface ne se bloque jamais.
#
# => PERSONNALISE TES COMMANDES dans handle_command() et
#    la table APPS ci-dessous !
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
    """Ouvre une application par son nom (voir APPS ci-dessus)."""
    target = APPS.get(name.lower(), name)
    try:
        if sys.platform == "win32":
            os.startfile(target)  # noqa: S606
        else:
            subprocess.Popen(["xdg-open", target],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return f"Ouverture de {name}..."
    except Exception as exc:
        return f"Impossible d'ouvrir {name} : {exc}"


def handle_command(text):
    """Traite une commande tapee ou dictee. Renvoie la reponse.

    Ajoute tes propres regles ici, par exemple :
        if t.startswith('note '):
            ... ajouter a la note express ...
    """
    t = (text or "").lower().strip()
    if not t:
        return ""

    # "ouvre <appli>" -> lance l'application Windows
    if t.startswith("ouvre "):
        return open_app(t[6:].strip())

    # "cherche <mots>" -> recherche Google dans le navigateur
    if t.startswith("cherche "):
        query = t[8:].strip().replace(" ", "+")
        webbrowser.open("https://www.google.com/search?q=" + query)
        return "Recherche lancee."

    # "quelle heure ..." -> reponse
    if "heure" in t:
        return "Il est " + datetime.datetime.now().strftime("%H:%M") + "."

    # "date" -> reponse
    if "date" in t:
        return "Nous sommes le " + datetime.date.today().strftime("%d/%m/%Y") + "."

    return "Commande inconnue : " + text


class VoiceWorker(QThread):
    """Enregistre une phrase puis la transcrit (thread separe)."""

    transcript = Signal(str)   # texte reconnu
    failed = Signal(str)       # message d'erreur lisible

    SAMPLE_RATE = 16000
    MAX_SECONDS = 8
    SPEECH_LEVEL = 0.02        # seuil de detection de la voix
    SILENCE_SECONDS = 0.8      # fin de phrase apres ce silence

    def run(self):
        try:
            import numpy as np
            import sounddevice as sd
        except Exception:
            self.failed.emit("Installe les dependances : pip install -r requirements.txt")
            return
        try:
            chunks = []
            state = {"got_speech": False, "silence": 0.0}

            def callback(indata, frames, time_info, status):
                level = float(np.abs(indata).mean()) / 32768.0
                chunks.append(indata.copy())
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

            self._recognize(chunks)
        except Exception as exc:
            self.failed.emit("Micro indisponible : " + str(exc))

    def _recognize(self, chunks):
        try:
            import speech_recognition as sr
        except Exception:
            self.failed.emit("pip install SpeechRecognition")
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
