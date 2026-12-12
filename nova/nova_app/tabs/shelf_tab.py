# ============================================================
# NOVA - tabs/shelf_tab.py
# Etagere a fichiers : glisser-deposer, acces en 1 clic,
# session en cours uniquement.
# ============================================================
import os
import subprocess
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QListWidget, QListWidgetItem, QVBoxLayout

from nova_app.widgets import Card


class ShelfTab(Card):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)
        hint = QLabel("Glisse des fichiers ou dossiers ici, puis 1 clic pour ouvrir "
                      "(session en cours)")
        hint.setObjectName("Muted")
        lay.addWidget(hint)
        self.list = QListWidget()
        self.list.setAcceptDrops(True)
        self.list.itemDoubleClicked.connect(self._open)
        self.list.installEventFilter(self)
        lay.addWidget(self.list, 1)
        self._paths = []

    def eventFilter(self, watched, event):
        if event.type() == event.Type.DragEnter:
            if event.mimeData().hasUrls():
                event.acceptProposedAction()
                return True
        elif event.type() == event.Type.Drop:
            for url in event.mimeData().urls():
                path = url.toLocalFile()
                if path and path not in self._paths:
                    self._paths.append(path)
                    QListWidgetItem(" " + os.path.basename(path), self.list)
            return True
        return super().eventFilter(watched, event)

    def _open(self, item):
        index = self.list.row(item)
        if not (0 <= index < len(self._paths)):
            return
        path = self._paths[index]
        try:
            if sys.platform == "win32":
                os.startfile(path)  # noqa: S606
            else:
                subprocess.Popen(["xdg-open", path],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
