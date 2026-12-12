"""Panneau flottant principal : mode encoche (notch) + mode developpe.

Inspiré des apps "notch" (Vayli / Dynamic Island) :
- compact : petite encoche horizontale ancree en haut au centre de l'ecran ;
- survol  : le panneau se developpe automatiquement ;
- sortie  : la souris quitte le panneau -> il se replie (configurable) ;
- Ctrl+Alt+N ou l'icone de notification : afficher/masquer completement.
"""
from PySide6.QtCore import QTime, QTimer, QEvent, Qt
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
    COMPACT_SIZE = (190, 34)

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
        self.hover_expand = True
        self.collapse_on_leave = True

        self._collapse_timer = QTimer(self)
        self._collapse_timer.setSingleShot(True)
        self._collapse_timer.setInterval(350)
        self._collapse_timer.timeout.connect(self._auto_collapse)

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
        compact_lay = QHBoxLayout(self.compact_view)
        compact_lay.setContentsMargins(12, 2, 12, 2)
        compact_lay.setSpacing(8)
        logo = QLabel("NOVA")
        logo.setObjectName("CompactBrand")
        self.compact_clock = QLabel("")
        self.compact_clock.setObjectName("Muted")
        expand_btn = QPushButton("v")
        expand_btn.setObjectName("Ghost")
        expand_btn.setCursor(Qt.PointingHandCursor)
        expand_btn.setFixedWidth(26)
        expand_btn.clicked.connect(self.expand)
        compact_lay.addWidget(logo)
        compact_lay.addStretch(1)
        compact_lay.addWidget(self.compact_clock)
        compact_lay.addStretch(1)
        compact_lay.addWidget(expand_btn)

        root_inner.addWidget(self.compact_view)
        root_inner.addWidget(self.body)
        self.body.hide()
        self.setFixedSize(*self.COMPACT_SIZE)

        self.clock_timer = QTimer(self)
        self.clock_timer.setInterval(20000)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start()
        self._update_clock()

        self.installEventFilter(self)

    # --- ancrage ecran -------------------------------------------------
    def _screen_geo(self):
        from PySide6.QtGui import QGuiApplication
        screen = self.screen() or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def anchor_compact(self):
        geo = self._screen_geo()
        self.move(
            geo.x() + (geo.width() - self.COMPACT_SIZE[0]) // 2,
            geo.y(),
        )
        self._update_clock()

    def anchor_expanded(self):
        geo = self._screen_geo()
        self.move(
            geo.x() + (geo.width() - self.EXPANDED_SIZE[0]) // 2,
            geo.y() + 6,
        )

    def _update_clock(self):
        self.compact_clock.setText(QTime.currentTime().toString("HH:mm"))

    # --- survol (style Vayli) ------------------------------------------
    def enterEvent(self, event):
        if self.compact and self.hover_expand:
            self.expand()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self.compact and self.collapse_on_leave:
            self._collapse_timer.start()
        super().leaveEvent(event)

    def _auto_collapse(self):
        if self.collapse_on_leave and not self.compact and not self.underMouse():
            self.collapse()

    # --- navigation -----------------------------------------------------
    def _open_settings(self):
        if self.settings_requested is not None:
            self.settings_requested()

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
        from PySide6.QtCore import QPropertyAnimation
        if self.compact:
            self.anchor_compact()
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
        if not self.compact:
            return
        self._collapse_timer.stop()
        self.compact = False
        self.compact_view.hide()
        self.body.show()
        self.setFixedSize(*self.EXPANDED_SIZE)
        self.anchor_expanded()

    def collapse(self):
        if self.compact:
            return
        self.compact = True
        self.body.hide()
        self.compact_view.show()
        self.setFixedSize(*self.COMPACT_SIZE)
        self.anchor_compact()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.collapse()
        else:
            super().keyPressEvent(event)

    # --- deplacement manuel (mode developpe) ----------------------------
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

    def restore_position(self):
        """L'encoche s'ancre toujours en haut au centre de l'ecran."""
        self.anchor_compact()

    def closeEvent(self, event):
        event.ignore()
        self.hide()
