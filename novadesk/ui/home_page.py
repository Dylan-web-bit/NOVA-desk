"""Page d'accueil : grille de tuiles comme l'ecran Home de Vayli."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget

TILES = [
    ("notes", "Notes", "📝"),
    ("timer", "Minuteur", "⏱"),
    ("stats", "Statistiques", "📊"),
    ("control", "Controle PC", "🖥"),
    ("media", "Multimedia", "🎵"),
    ("ai", "Assistant IA", "🤖"),
    ("transfer", "Transfert", "📱"),
]


class HomePage(QWidget):
    def __init__(self, open_page, parent=None):
        super().__init__(parent)
        self.open_page = open_page
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)
        title = QLabel("Accueil")
        title.setObjectName("PanelTitle")
        lay.addWidget(title)
        hint = QLabel("Passez la souris sur une tuile, cliquez pour ouvrir l'outil.")
        hint.setObjectName("Muted")
        lay.addWidget(hint)

        grid = QGridLayout()
        grid.setSpacing(10)
        for i, (key, label, icon) in enumerate(TILES):
            tile = QPushButton(f"{icon}\n{label}")
            tile.setObjectName("Tile")
            tile.setCursor(Qt.PointingHandCursor)
            tile.setMinimumHeight(88)
            tile.clicked.connect(lambda _=False, k=key: self.open_page(k))
            grid.addWidget(tile, i // 3, i % 3)
        lay.addLayout(grid)
        lay.addStretch(1)
