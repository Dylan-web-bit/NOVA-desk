# ============================================================
# Vayli-HUD - drawer.py
# Le tiroir d'outils visible quand l'encoche est deployee :
# assistant vocal, presse-papiers (5 derniers), medias,
# minuteur rapide, notes express, etagere a fichiers.
# ============================================================
import os
import subprocess
import sys

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QTextEdit, QVBoxLayout,
)

from vayli.voice import handle_command, VoiceWorker
from vayli.win_tools import media_key


def _tool_card(title):
    """Petite carte grise avec titre cyan, commune aux 6 outils."""
    card = QFrame()
    card.setObjectName("ToolCard")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(8, 5, 8, 5)
    lay.setSpacing(3)
    head = QLabel(title)
    head.setObjectName("ToolTitle")
    lay.addWidget(head)
    return card, lay


class Drawer(QFrame):
    activity = Signal(str)   # texte a afficher dans la pilule (minuteur)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(540, 190)
        self.setObjectName("Drawer")

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 7, 10, 7)
        root.setSpacing(4)

        grid = QGridLayout()
        grid.setSpacing(5)
        root.addLayout(grid, 1)

        # ---------- 1. Assistant vocal ----------
        voice_card, vlay = _tool_card("ASSISTANT VOCAL")
        self.voice_live = QLabel("Clique le micro et parle, ou tape une commande")
        self.voice_live.setObjectName("Muted")
        self.voice_live.setWordWrap(True)
        vlay.addWidget(self.voice_live)
        row = QHBoxLayout()
        row.setSpacing(4)
        self.voice_input = QLineEdit()
        self.voice_input.setPlaceholderText("ouvre calculatrice, cherche chats...")
        self.voice_input.returnPressed.connect(self._on_typed)
        self.mic_btn = QPushButton("🎙")
        self.mic_btn.setFixedWidth(30)
        self.mic_btn.clicked.connect(self._on_mic)
        row.addWidget(self.voice_input, 1)
        row.addWidget(self.mic_btn)
        vlay.addLayout(row)
        grid.addWidget(voice_card, 0, 0)

        # ---------- 2. Presse-papiers ----------
        clip_card, clay = _tool_card("PRESSE-PAPIERS")
        self.clip_list = QListWidget()
        self.clip_list.setObjectName("SmallList")
        self.clip_list.itemClicked.connect(self._on_clip_click)
        clay.addWidget(self.clip_list)
        self._clip_items = []
        grid.addWidget(clip_card, 0, 1)

        # ---------- 3. Medias ----------
        media_card, mlay = _tool_card("MUSIQUE")
        self.media_title = QLabel("Titre inconnu")
        self.media_title.setObjectName("Muted")
        mlay.addWidget(self.media_title)
        brow = QHBoxLayout()
        brow.setSpacing(4)
        for key, label in (("prev", "⏮"), ("play", "⏯"), ("next", "⏭"), ("mute", "🔇")):
            btn = QPushButton(label)
            btn.setFixedWidth(28)
            btn.clicked.connect(lambda _=False, k=key: media_key(k))
            brow.addWidget(btn)
        brow.addStretch(1)
        mlay.addLayout(brow)
        grid.addWidget(media_card, 0, 2)

        # ---------- 4. Minuteur rapide ----------
        timer_card, tlay = _tool_card("MINUTEUR")
        chips = QHBoxLayout()
        chips.setSpacing(4)
        self.timer_left = QLabel("--:--")
        self.timer_left.setObjectName("Timer")
        for minutes in (1, 5, 25):
            btn = QPushButton(f"{minutes} min")
            btn.setFixedHeight(18)
            btn.clicked.connect(lambda _=False, m=minutes: self._start_timer(m))
            chips.addWidget(btn)
        stop = QPushButton("✕")
        stop.setFixedWidth(26)
        stop.setFixedHeight(18)
        stop.clicked.connect(self._stop_timer)
        chips.addWidget(stop)
        chips.addStretch(1)
        tlay.addLayout(chips)
        tlay.addWidget(self.timer_left)
        grid.addWidget(timer_card, 1, 0)

        # ---------- 5. Notes express ----------
        notes_card, nlay = _tool_card("NOTES EXPRESS")
        self.notes = QTextEdit()
        self.notes.setObjectName("Notes")
        self.notes.setPlaceholderText("Ecris une idee, sauvegarde auto...")
        nlay.addWidget(self.notes)
        grid.addWidget(notes_card, 1, 1)

        # ---------- 6. Etagere a fichiers ----------
        shelf_card, slay = _tool_card("ETAGERE")
        self.shelf_hint = QLabel("Depose un fichier ici")
        self.shelf_hint.setObjectName("Muted")
        self.shelf_hint.setAlignment(Qt.AlignCenter)
        self.shelf_hint.setAcceptDrops(True)
        self.shelf_hint.installEventFilter(self)
        slay.addWidget(self.shelf_hint)
        self.shelf_list = QListWidget()
        self.shelf_list.setObjectName("SmallList")
        self.shelf_list.setAcceptDrops(True)
        self.shelf_list.itemClicked.connect(self._on_shelf_click)
        self.shelf_list.installEventFilter(self)
        slay.addWidget(self.shelf_list)
        self._shelf_paths = []
        grid.addWidget(shelf_card, 1, 2)

        # ---------- minuteur ----------
        self._timer_end = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick_timer)

        # ---------- notes : sauvegarde auto ----------
        self._notes_path = os.path.join(
            os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
            "VayliHUD", "notes.txt")
        self._load_notes()
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._save_notes)
        self.notes.textChanged.connect(lambda: self._save_timer.start(800))

        # ---------- presse-papiers systeme ----------
        from PySide6.QtWidgets import QApplication
        app_clip = QApplication.clipboard()
        app_clip.dataChanged.connect(lambda: self._on_clipboard(app_clip))

    # ----------------------------------------------------------
    # Vocal
    # ----------------------------------------------------------
    def _on_typed(self):
        self.voice_live.setText(handle_command(self.voice_input.text()))
        self.voice_input.clear()

    def _on_mic(self):
        self.mic_btn.setEnabled(False)
        self.voice_live.setText("Ecoute... parle maintenant")
        self._worker = VoiceWorker()
        self._worker.transcript.connect(self._on_transcript)
        self._worker.failed.connect(self._on_voice_fail)
        self._worker.finished.connect(lambda: self.mic_btn.setEnabled(True))
        self._worker.start()

    def _on_transcript(self, text):
        self.voice_live.setText(handle_command(text))

    def _on_voice_fail(self, message):
        self.voice_live.setText(message)

    # ----------------------------------------------------------
    # Presse-papiers : garde les 5 derniers textes
    # ----------------------------------------------------------
    def _on_clipboard(self, clip):
        txt = clip.text().strip()
        if not txt or (self._clip_items and self._clip_items[0] == txt):
            return
        if txt in self._clip_items:
            self._clip_items.remove(txt)
        self._clip_items.insert(0, txt)
        self._clip_items = self._clip_items[:5]
        self._refresh_clip()

    def _refresh_clip(self):
        self.clip_list.clear()
        for txt in self._clip_items:
            QListWidgetItem(txt, self.clip_list)

    def _on_clip_click(self, item):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(item.text())  # puis Ctrl+V

    # ----------------------------------------------------------
    # Minuteur
    # ----------------------------------------------------------
    def _start_timer(self, minutes):
        import time as _time
        self._timer_end = _time.time() + minutes * 60
        self._timer.start(500)

    def _stop_timer(self):
        self._timer.stop()
        self._timer_end = None
        self.timer_left.setText("--:--")
        self.activity.emit(None)

    def _tick_timer(self):
        import time as _time
        if self._timer_end is None:
            return
        left = max(0, int(self._timer_end - _time.time()))
        txt = f"{left // 60:02d}:{left % 60:02d}"
        self.timer_left.setText(txt)
        self.activity.emit("⏱ " + txt)
        if left == 0:
            self._stop_timer()
            self.activity.emit("✔ Fini !")

    # ----------------------------------------------------------
    # Notes : %LOCALAPPDATA%/VayliHUD/notes.txt
    # ----------------------------------------------------------
    def _load_notes(self):
        try:
            with open(self._notes_path, "r", encoding="utf-8") as fh:
                self.notes.setPlainText(fh.read())
        except OSError:
            pass

    def _save_notes(self):
        try:
            os.makedirs(os.path.dirname(self._notes_path), exist_ok=True)
            with open(self._notes_path, "w", encoding="utf-8") as fh:
                fh.write(self.notes.toPlainText())
        except OSError:
            pass

    # ----------------------------------------------------------
    # Etagere : glisser-deposer de fichiers
    # ----------------------------------------------------------
    def eventFilter(self, watched, event):
        if event.type() == event.Type.DragEnter:
            if event.mimeData().hasUrls():
                event.acceptProposedAction()
                return True
        elif event.type() == event.Type.Drop:
            for url in event.mimeData().urls():
                path = url.toLocalFile()
                if path and path not in self._shelf_paths:
                    self._shelf_paths.append(path)
                    QListWidgetItem("📄 " + os.path.basename(path), self.shelf_list)
            return True
        return super().eventFilter(watched, event)

    def _on_shelf_click(self, item):
        index = self.shelf_list.row(item)
        if 0 <= index < len(self._shelf_paths):
            path = self._shelf_paths[index]
            try:
                if sys.platform == "win32":
                    os.startfile(path)  # noqa: S606
                else:
                    subprocess.Popen(["xdg-open", path],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass
