"""Module Assistant IA : conversation + confirmation des actions sensibles."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QTextEdit,
    QVBoxLayout, QWidget,
)

from novadesk.core.settings import Settings
from novadesk.security.confirmation import ConfirmationGate


class AIPage(QWidget):
    def __init__(self, engine: "AssistantEngine", gate: ConfirmationGate, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.gate = gate
        self.history = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        head = QHBoxLayout()
        title = QLabel("Assistant IA")
        title.setObjectName("PanelTitle")
        clear_btn = QPushButton("Nouvelle conversation")
        clear_btn.setObjectName("Ghost")
        clear_btn.clicked.connect(self._clear)
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(clear_btn)
        lay.addLayout(head)

        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        lay.addWidget(self.chat, 1)

        self.status = QLabel("")
        self.status.setObjectName("Muted")
        lay.addWidget(self.status)

        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Posez votre question en francais...")
        self.input.returnPressed.connect(self.send)
        send_btn = QPushButton("Envoyer")
        send_btn.setObjectName("Primary")
        send_btn.clicked.connect(self.send)
        row.addWidget(self.input, 1)
        row.addWidget(send_btn)
        lay.addLayout(row)

        self.engine.reply_ready.connect(self._on_reply)
        self.engine.error.connect(self._on_error)
        self.engine.tool_used.connect(
            lambda desc: self._append(f"[{desc}]", "muted")
        )
        self.engine.busy_changed.connect(self._on_busy)
        self.gate.requested.connect(self._on_confirm_request)

        if self.engine.history:
            self._append("Conversation precedente restauree :", "muted")
            for message in self.engine.history[-10:]:
                if message["role"] == "user":
                    self._append(f"Vous : {message['content']}", "user")
                elif message.get("content"):
                    self._append(f"Assistant : {message['content']}")
        else:
            self._append(
                "Bonjour ! Je suis l'assistant de NOVA DESK. Configurez votre cle API "
                "dans les Parametres, puis posez-moi vos questions.", "muted"
            )

    def _append(self, text, kind="normal"):
        colors = {
            "normal": "#e9e9f0",
            "user": "#7c6cff",
            "error": "#e5484d",
            "muted": "#9a9aab",
        }
        self.chat.append(
            f'<span style="color:{colors.get(kind, "#e9e9f0")}">{text}</span>'
        )

    def send(self):
        text = self.input.text().strip()
        if not text or not self.input.isEnabled():
            return
        self._append(f"Vous : {text}", "user")
        self.input.clear()
        self.engine.send(text)

    def _on_reply(self, answer):
        self._append(f"Assistant : {answer}")

    def _on_error(self, message):
        self._append(f"Erreur : {message}", "error")

    def _on_busy(self, busy):
        self.status.setText("L'assistant reflechit..." if busy else "")
        self.input.setEnabled(not busy)

    def _on_confirm_request(self, title, description):
        """Dialogue modal dans le thread UI, reponse renvoyee au worker."""
        answer = QMessageBox.question(self, title, description)
        self.gate.resolve(answer == QMessageBox.Yes)

    def _clear(self):
        self.engine.clear_history()
        self.chat.clear()
