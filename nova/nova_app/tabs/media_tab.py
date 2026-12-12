# ============================================================
# NOVA - tabs/media_tab.py
# Lecteur multimedia : controle de la lecture en cours via les
# touches media Windows (Spotify, VLC...).
# Honnete : Windows n'expose pas le titre sans module natif,
# donc pochette/titre/progression sont des emplacements fixes.
# ============================================================
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from nova_app.media_keys import media_key
from nova_app.widgets import Card


class MediaTab(Card):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(12)

        self.cover = QLabel("♪")
        self.cover.setFixedSize(110, 110)
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setStyleSheet(
            "background:#121215; border:1px solid #222226; border-radius:12px;"
            "font-size:44px; color:#00F5D4;")
        lay.addWidget(self.cover)

        right = QVBoxLayout()
        right.setSpacing(4)
        self.title = QLabel("Titre en cours")
        self.title.setStyleSheet("font-size:15px; font-weight:700;")
        self.artist = QLabel("Windows n'expose pas le titre (module natif requis) ; "
                             "les boutons pilotent le lecteur actif.")
        self.artist.setObjectName("Muted")
        self.artist.setWordWrap(True)
        right.addWidget(self.title)
        right.addWidget(self.artist)

        self.progress = QSlider(Qt.Horizontal)
        self.progress.setRange(0, 100)
        self.progress.setEnabled(False)
        right.addWidget(self.progress)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        for key, label in (("prev", "⏮"), ("play", "⏯"), ("next", "⏭"),
                           ("voldown", "🔉"), ("volup", "🔊")):
            btn = QPushButton(label)
            btn.setFixedSize(40, 30)
            btn.clicked.connect(lambda _=False, k=key: media_key(k))
            btns.addWidget(btn)
        btns.addStretch(1)
        right.addLayout(btns)
        right.addStretch(1)
        lay.addLayout(right, 1)
