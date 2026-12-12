# ============================================================
# NOVA - tabs/voice_tab.py
# Assistant vocal NOVA : onde sonore du micro, transcription
# en direct, commandes PC. Previens le parent quand NOVA
# ecoute pour faire briller les yeux.
# ============================================================
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from nova_app.voice import handle_command, VoiceWorker
from nova_app.widgets import Card, PulseBar


class VoiceTab(Card):
    listening_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)

        self.pulse = PulseBar()
        lay.addWidget(self.pulse, 1)

        self.live = QLabel("Clique le micro et parle, ou tape une commande")
        self.live.setObjectName("Muted")
        self.live.setWordWrap(True)
        lay.addWidget(self.live)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.input = QLineEdit()
        self.input.setPlaceholderText("ouvre calculatrice, cherche chats, quelle heure...")
        self.input.returnPressed.connect(self._on_typed)
        self.mic_btn = QPushButton("Micro")
        self.mic_btn.setObjectName("Accent")
        self.mic_btn.clicked.connect(self._on_mic)
        row.addWidget(self.input, 1)
        row.addWidget(self.mic_btn)
        lay.addLayout(row)

        self._worker = None

    # le niveau sonore arrive du micro du thread (via la fenetre)
    def set_level(self, level):
        self.pulse.set_level(level)

    def _on_typed(self):
        self.live.setText(handle_command(self.input.text()))
        self.input.clear()

    def _on_mic(self):
        if self._worker and self._worker.isRunning():
            return
        self.mic_btn.setEnabled(False)
        self.listening_changed.emit(True)
        self.live.setText("Ecoute... parle maintenant")
        self._worker = VoiceWorker()
        self._worker.transcript.connect(self._on_transcript)
        self._worker.failed.connect(self._on_fail)
        self._worker.finished.connect(self._on_done)
        self._worker.start()

    def _on_transcript(self, text):
        self.live.setText(handle_command(text))

    def _on_fail(self, message):
        self.live.setText(message)

    def _on_done(self):
        self.mic_btn.setEnabled(True)
        self.listening_changed.emit(False)
