"""Panneau flottant principal : mode compact + mode developpe, glissable."""
from PySide6.QtCore import QEvent, QPropertyAnimation, Qt, QTimer
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QStackedWidget,
    QVBoxLayout, QWidget,
)

PAGES = [
    ("notes", "Notes"),
    ("stats", "Statistiques"),
    ("control", "Controle PC"),
    ("media", "Multimedia"),
    ("ai", "Assistant IA"),
    ("transfer", "Transfert"),
    ("timer", "Minuteur"),
]


class MainPanel(QWidget):
    """Fenetre sans bordure, toujours au-dessus, deux modes d'affichage."""

    EXPANDED_SIZE = (780, 620)
    COMPACT_SIZE = (52, 300)

    def __init__(self, pages: dict, settings, parent=None, settings_requested=None):
        super().__init__(
            parent,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool,
        )
        self.settings = settings
        self.pages = pages
        self.compact = True
        self._drag_pos = None
        self.settings_requested = settings_requested

        self.setAttribute(Qt.WA_TranslucentBackground)
        self.root = QFrame(self)
        self.root.setObjectName("Root")
        from PySide6.QtWidgets import QGraphicsDropShadowEffect
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(30)
        shadow.setOffset(0, 4)
        self.root.setGraphicsEffect(shadow)

        self.root_lay = QVBoxLayout(self)
        self.root_lay.setContentsMargins(14, 14, 14, 14)
        self.root_lay.addWidget(self.root)

        root_inner = QVBoxLayout(self.root)
        root_inner.setContentsMargins(0, 0, 0, 0)

        self.body = QWidget(self.root)
        body_lay = QHBoxLayout(self.body)
        body_lay.setContentsMargins(8, 8, 8, 8)
        body_lay.setSpacing(8)

        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(150)
        side_lay = QVBoxLayout(self.sidebar)
        side_lay.setContentsMargins(4, 4, 4, 4)
        side_lay.setSpacing(4)
        brand = QLabel("NOVA DESK")
        brand.setObjectName("PanelTitle")
        side_lay.addWidget(brand)
        side_lay.addSpacing(6)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self._nav_buttons = {}
        for key, label in PAGES:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self.show_page(k))
            self.nav_group.addButton(btn)
            side_lay.addWidget(btn)
            self._nav_buttons[key] = btn
        side_lay.addStretch(1)
        params_btn = QPushButton("Parametres")
        params_btn.setObjectName("Ghost")
        params_btn.clicked.connect(self._open_settings)
        side_lay.addWidget(params_btn)
        self.shrink_btn = QPushButton("Reduire")
        self.shrink_btn.setObjectName("Ghost")
        self.shrink_btn.clicked.connect(self.collapse)
        side_lay.addWidget(self.shrink_btn)
        body_lay.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        for key, _label in PAGES:
            widget = pages.get(key)
            self.stack.addWidget(widget if widget is not None else QWidget())
        body_lay.addWidget(self.stack, 1)

        self.compact_view = QFrame(self.root)
        compact_lay = QVBoxLayout(self.compact_view)
        compact_lay.setContentsMargins(4, 8, 4, 8)
        compact_lay.setSpacing(6)
        logo = QLabel("N")
        logo.setObjectName("CompactBrand")
        logo.setAlignment(Qt.AlignCenter)
        expand_btn = QPushButton(">")
        expand_btn.setObjectName("Ghost")
        expand_btn.setCursor(Qt.PointingHandCursor)
        expand_btn.clicked.connect(self.expand)
        compact_lay.addWidget(logo)
        compact_lay.addStretch(1)
        compact_lay.addWidget(expand_btn)
        compact_lay.addStretch(1)
        compact_lay.addWidget(self._mini_button("N", "notes"))
        compact_lay.addWidget(self._mini_button("S", "stats"))
        compact_lay.addWidget(self._mini_button("C", "control"))

        root_inner.addWidget(self.compact_view)
        root_inner.addWidget(self.body)
        self.body.hide()
        self.setFixedSize(*self.COMPACT_SIZE)

        self.installEventFilter(self)

    def _open_settings(self):
        if self.settings_requested is not None:
            self.settings_requested()

    def _mini_button(self, letter, page_key):
        btn = QPushButton(letter)
        btn.setFixedSize(34, 34)
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda: (self.expand(), self.show_page(page_key)))
        return btn

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonPress and self._hit_background(event.position()):
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        elif event.type() == QEvent.MouseMove and self._drag_pos is not None:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
        elif event.type() in (QEvent.MouseButtonRelease,):
            self._drag_pos = None
        return super().eventFilter(obj, event)

    def _hit_background(self, pos):
        child = self.childAt(pos.toPoint())
        return child is None or child in (self.root, self.body, self.compact_view)

    def show_page(self, key):
        for i, (page_key, _label) in enumerate(PAGES):
            if page_key == key:
                self.stack.setCurrentIndex(i)
                break
        for k, btn in self._nav_buttons.items():
            btn.setChecked(k == key)

    def toggle(self):
        if self.isVisible():
            self.hide()
        else:
            self.show_animated()

    def show_animated(self):
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self.activateWindow()
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(180)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.start(QPropertyAnimation.DeleteWhenStopped)

    def expand(self):
        self.compact = False
        self.compact_view.hide()
        self.body.show()
        self.setFixedSize(*self.EXPANDED_SIZE)

    def collapse(self):
        self.compact = True
        self.body.hide()
        self.compact_view.show()
        self.setFixedSize(*self.COMPACT_SIZE)
        self.save_position()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)

    def save_position(self):
        pos = self.pos()
        self.settings.set("ui.position", [pos.x(), pos.y()])

    def restore_position(self):
        pos = self.settings.get("ui.position")
        if pos and len(pos) == 2:
            self.move(int(pos[0]), int(pos[1]))

    def closeEvent(self, event):
        event.ignore()
        self.hide()
        self.save_position()
