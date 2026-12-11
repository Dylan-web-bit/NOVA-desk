"""Module Multimédia : lecture/pause, pistes, volume, muet."""
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from novadesk.modules.media_controls import media


class MediaPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(12)

        title = QLabel("Commandes multimedia")
        title.setObjectName("PanelTitle")
        lay.addWidget(title)

        hint = QLabel(
            "Ces commandes agissent sur le lecteur actif de Windows "
            "(Spotify, VLC, navigateur, Windows Media Player...)."
        )
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        row = QHBoxLayout()
        prev_btn = QPushButton("Precedent")
        play_btn = QPushButton("Lecture / Pause")
        play_btn.setObjectName("Primary")
        next_btn = QPushButton("Suivant")
        prev_btn.clicked.connect(media.previous_track)
        play_btn.clicked.connect(media.play_pause)
        next_btn.clicked.connect(media.next_track)
        row.addWidget(prev_btn)
        row.addWidget(play_btn, 1)
        row.addWidget(next_btn)
        lay.addLayout(row)

        vol_row = QHBoxLayout()
        down = QPushButton("Volume -")
        mute_btn = QPushButton("Muet")
        mute_btn.setObjectName("Danger")
        up = QPushButton("Volume +")
        down.clicked.connect(media.volume_down)
        mute_btn.clicked.connect(media.mute)
        up.clicked.connect(media.volume_up)
        vol_row.addWidget(down)
        vol_row.addWidget(mute_btn)
        vol_row.addWidget(up)
        lay.addLayout(vol_row)
        lay.addStretch(1)
