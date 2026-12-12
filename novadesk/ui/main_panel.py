"""Panneau flottant principal : encoche (notch) + panneau developpe.

Fidele au concept Vayli / Dynamic Island :
- au repos : encoche noire fine, collee au bord superieur, centree,
  avec des yeux qui suivent le curseur et l'heure ;
- activite en direct dans l'encoche (minuteur en cours) ;
- survol / clic : le panneau se deploie vers le bas avec animation ;
- la souris s'eloigne : le panneau se replie (configurable) ;
- Ctrl+Alt+N ou l'icone de notification : afficher/masquer.
"""
from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QRect, QTime, QTimer, Qt
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget,
)

PAGES = [
    ("home", "Accueil"),
    ("notes", "Notes"),
    ("stats", "Statistiques"),
    ("control", "Controle PC"),
    ("media", "Multimedia"),
    ("ai", "Assistant IA"),
    ("transfer", "Transfert"),
    ("timer", "Minuteur"),
]

QWIDGETSIZE_MAX = 16777215


class MainPanel(QWidget):
    """Fenetre sans bordure, toujours au-dessus, deux modes d'affichage."""

    EXPANDED_SIZE = (780, 620)
    COMPACT_SIZE = (230, 32)

    def __init__(self, pages: dict, settings, parent=None, settings_requested=None):
        super().__init__(
            parent,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool,
        )
        self.settings = settings
        self.pages = pages
        self.compact = True
        self._drag_pos = None
        self._activity = None
        self._anim = None
        self.settings_requested = settings_requested
        self.hover_expand = True
        self.collapse_on_leave = True
        self.notch_eyes = True
        self.notch_opacity = 100

        self._collapse_timer = QTimer(self)
        self._collapse_timer.setSingleShot(True)
        self._collapse_timer.setInterval(350)
        self._collapse_timer.timeout.connect(self._auto_collapse)

        self.setAttribute(Qt.WA_TranslucentBackground)
        self.root = QFrame(self)
        self.root.setObjectName("Root")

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
        compact_lay.setContentsMargins(14, 2, 14, 2)
        compact_lay.setSpacing(10)
        self.eyes = None
        logo = QLabel("NOVA")
        logo.setObjectName("CompactBrand")
        self.compact_clock = QLabel("")
        self.compact_clock.setObjectName("CompactActivity")
        compact_lay.addWidget(logo)
        compact_lay.addStretch(1)
        compact_lay.addWidget(self.compact_clock)
        compact_lay.addStretch(1)
        self.compact_view.setCursor(Qt.PointingHandCursor)

        root_inner.addWidget(self.compact_view)
        root_inner.addWidget(self.body)
        self.body.hide()
        self.setFixedSize(*self.COMPACT_SIZE)

        self.clock_timer = QTimer(self)
        self.clock_timer.setInterval(20000)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start()
        self._apply_notch_style()
        self._update_clock()

        self.installEventFilter(self)

    # --- apparence de l'encoche ----------------------------------------
    def _apply_notch_style(self):
        """Au repos : noir pur, coins arrondis en bas seulement, lumiere d'appoint."""
        if self.compact:
            self.root_lay.setContentsMargins(8, 0, 8, 10)
            accent = self.settings.get("general.accent_color", "#7c6cff") \
                if self.settings else "#7c6cff"
            self.root.setStyleSheet(
                "#Root {"
                " background: #000000;"
                " border: none;"
                f" border-bottom: 2px solid {accent};"
                " border-radius: 0px 0px 16px 16px;"
                "}"
            )
            self.setWindowOpacity(max(0.2, self.notch_opacity / 100.0))
            if self.notch_eyes and self.eyes is None:
                from novadesk.ui.widgets import Eyes
                self.eyes = Eyes(self.compact_view)
                lay = self.compact_view.layout()
                lay.insertWidget(1, self.eyes)
            elif not self.notch_eyes and self.eyes is not None:
                self.eyes.deleteLater()
                self.eyes = None
        else:
            self.root_lay.setContentsMargins(14, 14, 14, 14)
            self.root.setStyleSheet("")
            self.setWindowOpacity(1.0)

    # --- ancrage ecran ---------------------------------------------------
    def _screen_geo(self):
        screen = self.screen() or QApplication.primaryScreen()
        return screen.availableGeometry()

    def _compact_rect(self, geo):
        return QRect(
            geo.x() + (geo.width() - self.COMPACT_SIZE[0]) // 2,
            geo.y(),
            self.COMPACT_SIZE[0],
            self.COMPACT_SIZE[1],
        )

    def _expanded_rect(self, geo):
        return QRect(
            geo.x() + (geo.width() - self.EXPANDED_SIZE[0]) // 2,
            geo.y() + 6,
            self.EXPANDED_SIZE[0],
            self.EXPANDED_SIZE[1],
        )

    def anchor_compact(self):
        self.setGeometry(self._compact_rect(self._screen_geo()))
        self._update_clock()

    def _update_clock(self):
        if self._activity:
            self.compact_clock.setText(self._activity)
            self.compact_clock.setObjectName("CompactBrand")
        else:
            self.compact_clock.setText(QTime.currentTime().toString("HH:mm"))
            self.compact_clock.setObjectName("CompactActivity")
        self.compact_clock.setStyleSheet("")

    # --- activite en direct (minuteur, ...) ------------------------------
    def set_activity(self, text):
        self._activity = text
        self._update_clock()

    # --- survol (style Vayli) --------------------------------------------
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

    def mousePressEvent(self, event):
        if self.compact and self.hover_expand:
            self.expand()
        super().mousePressEvent(event)

    # --- navigation --------------------------------------------------------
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
        if self.compact:
            self.anchor_compact()
        self.show()
        self.raise_()

    def _animate_to(self, target: QRect, on_done=None):
        self.setMinimumSize(0, 0)
        self.setMaximumSize(QWIDGETSIZE_MAX, QWIDGETSIZE_MAX)
        self._anim = QPropertyAnimation(self, b"geometry", self)
        self._anim.setDuration(240)
        self._anim.setStartValue(self.geometry())
        self._anim.setEndValue(target)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

        def done():
            self.setFixedSize(target.width(), target.height())
            self._anim = None
            if on_done:
                on_done()

        self._anim.finished.connect(done)
        self._anim.start(QPropertyAnimation.DeleteWhenStopped)

    def expand(self):
        if not self.compact or self._anim is not None:
            return
        self._collapse_timer.stop()
        self.compact = False
        geo = self._screen_geo()
        target = self._expanded_rect(geo)
        self.compact_view.hide()
        self.body.show()
        self._apply_notch_style()
        self.show_page("home")
        self._animate_to(target)

    def collapse(self):
        if self.compact or self._anim is not None:
            return
        self.compact = True
        geo = self._screen_geo()
        target = self._compact_rect(geo)

        def done():
            self.body.hide()
            self.compact_view.show()
            self._apply_notch_style()
            self._update_clock()

        self._animate_to(target, on_done=done)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.collapse()
        else:
            super().keyPressEvent(event)

    # --- deplacement manuel (panneau developpe) ---------------------------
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
