# ============================================================
# NOVA - notch.py
# Fenetre principale : encoche noire collee en haut au centre,
# toujours au premier plan, sans bordure Windows.
# - Etat reduit : pilule (150x34) avec les yeux vivants
# - Etat deploye : panneau 720x320 (coins 28px) avec en-tete
#   (yeux + onglet, batterie, parametres, fermer), zone
#   centrale a 7 onglets, dock d'icones en bas.
# Raccourci global : Ctrl+Espace. Echap : replier.
# ============================================================
import datetime

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRect, QTimer, Qt
from PySide6.QtGui import QColor, QCursor
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QDialog, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QMenu, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from nova_app.eyes import Eyes
from nova_app.hotkey import GlobalHotkey
from nova_app.mic_level import MicLevelWorker
from nova_app.stats_worker import StatsWorker
from nova_app.storage import Storage
from nova_app.theme import QSS
from nova_app.tabs.budget_tab import BudgetTab
from nova_app.tabs.home_tab import HomeTab
from nova_app.tabs.media_tab import MediaTab
from nova_app.tabs.perf_tab import PerfTab
from nova_app.tabs.shelf_tab import ShelfTab
from nova_app.tabs.voice_tab import VoiceTab
from nova_app.tabs.weather_tab import WeatherTab
from nova_app.weather import WeatherWorker

COMPACT = (150, 34)
EXPANDED = (720, 320)

TABS = [
    ("home",    "Home",       "\u2302"),   # ⌂
    ("weather", "Meteo",      "\u2601"),   # ☁
    ("perf",    "Performance", "\u25a4"),  # ▤
    ("media",   "Musique",    "\u266b"),   # ♫
    ("budget",  "Budget",     "\u00a4"),   # ¤
    ("shelf",   "Etagere",    "\u25a3"),   # ▣
    ("voice",   "NOVA Voix",  "\u25c9"),   # ◉
]


class SettingsDialog(QDialog):
    """Parametres : ville meteo + comportement des yeux."""

    def __init__(self, storage, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Parametres NOVA")
        self.setFixedSize(280, 120)
        self.storage = storage
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Ville meteo :"))
        self.city = QLineEdit(str(storage.get("city", "Paris")))
        lay.addWidget(self.city)
        row = QHBoxLayout()
        ok = QPushButton("Enregistrer")
        ok.setObjectName("Accent")
        ok.clicked.connect(self.accept)
        cancel = QPushButton("Annuler")
        cancel.clicked.connect(self.reject)
        row.addStretch(1)
        row.addWidget(cancel)
        row.addWidget(ok)
        lay.addLayout(row)


class HudWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NOVA")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(QSS)
        self.storage = Storage()
        self.expanded = False
        self._weather_data = None

        # ---------------- pilule ----------------
        self.pill = QWidget(self)
        self.pill.setObjectName("Pill")
        self.pill.setFixedSize(*COMPACT)
        pill_lay = QVBoxLayout(self.pill)
        pill_lay.setContentsMargins(0, 2, 0, 0)
        self.pill_eyes = Eyes(64, 16)
        self.pill_eyes.setToolTip("NOVA - survol ou Ctrl+Espace")
        pill_lay.addWidget(self.pill_eyes, 0, Qt.AlignCenter)
        self.pill.setCursor(Qt.PointingHandCursor)
        self.pill.setContextMenuPolicy(Qt.CustomContextMenu)
        self.pill.customContextMenuRequested.connect(self._pill_menu)

        # ---------------- panneau deploye ----------------
        self.panel = QWidget(self)
        self.panel.hide()
        pl = QVBoxLayout(self.panel)
        pl.setContentsMargins(16, 10, 16, 10)
        pl.setSpacing(6)

        # en-tete
        header = QHBoxLayout()
        header.setSpacing(8)
        self.head_eyes = Eyes(40, 12)
        header.addWidget(self.head_eyes)
        self.tab_title = QLabel("Home")
        self.tab_title.setObjectName("HeaderTitle")
        header.addWidget(self.tab_title)
        header.addStretch(1)
        self.battery_lbl = QLabel("")
        self.battery_lbl.setObjectName("BatteryGreen")
        header.addWidget(self.battery_lbl)
        self.settings_btn = QPushButton("Parametres")
        self.settings_btn.clicked.connect(self._open_settings)
        header.addWidget(self.settings_btn)
        self.close_btn = QPushButton("X")
        self.close_btn.setFixedWidth(28)
        self.close_btn.clicked.connect(self.collapse)
        header.addWidget(self.close_btn)
        pl.addLayout(header)

        # zone centrale : 7 onglets
        self.stack = QStackedWidget()
        pl.addWidget(self.stack, 1)
        self.home_tab = HomeTab()
        self.weather_tab = WeatherTab(self._set_city)
        self.perf_tab = PerfTab()
        self.media_tab = MediaTab()
        self.budget_tab = BudgetTab()
        self.shelf_tab = ShelfTab()
        self.voice_tab = VoiceTab()
        self.voice_tab.listening_changed.connect(self._set_listening)
        for tab in (self.home_tab, self.weather_tab, self.perf_tab,
                    self.media_tab, self.budget_tab, self.shelf_tab,
                    self.voice_tab):
            self.stack.addWidget(tab)

        # dock d'icones
        dock_widget = QWidget()
        dock_widget.setFixedHeight(44)
        dock = QHBoxLayout(dock_widget)
        dock.setContentsMargins(40, 2, 40, 2)
        dock.setSpacing(10)
        dock.addStretch(1)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._dock_btns = {}
        for index, (key, name, icon) in enumerate(TABS):
            btn = QPushButton(icon)
            btn.setObjectName("DockBtn")
            btn.setFixedSize(34, 34)
            btn.setCheckable(True)
            btn.setToolTip(name)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=index, n=name:
                                self._select_tab(i, n))
            self._group.addButton(btn, index)
            self._dock_btns[key] = btn
            dock.addWidget(btn)
        dock.addStretch(1)
        pl.addWidget(dock_widget)
        self._dock_btns["home"].setChecked(True)

        # ---------------- etat + animation ----------------
        self._anim = QPropertyAnimation(self, b"geometry")
        self._anim.setDuration(280)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.finished.connect(self._on_anim_done)
        self._collapse_timer = QTimer(self)
        self._collapse_timer.setSingleShot(True)
        self._collapse_timer.timeout.connect(self._auto_collapse)

        self.setFixedSize(*COMPACT)
        self.setGeometry(self._target_rect(COMPACT))

        # ---------------- workers ----------------
        self.stats = StatsWorker(self)
        self.stats.updated.connect(self._on_stats)
        self.stats.start()
        self.mic = None
        self.hotkey = GlobalHotkey(self, self.toggle)
        self._weather_worker = None
        self._weather_done = False

    # ---------------- style peint ----------------
    def paintEvent(self, event):
        p = self._painter()
        p.end()

    def _painter(self):
        from PySide6.QtGui import QPainter
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.expanded:
            from PySide6.QtGui import QPainterPath
            from PySide6.QtCore import QRectF
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5),
                                28, 28)
            p.fillPath(path, QColor("#08080A"))
            p.setPen(QColor("#222226"))
            p.drawPath(path)
        else:
            from PySide6.QtGui import QPainterPath
            from PySide6.QtCore import QRectF
            # encoche : coins arrondis en bas seulement
            path = QPainterPath()
            r = 16
            rect = QRectF(self.rect())
            path.moveTo(rect.left(), rect.top())
            path.lineTo(rect.right(), rect.top())
            path.lineTo(rect.right(), rect.bottom() - r)
            path.quadTo(rect.right(), rect.bottom(),
                        rect.right() - r, rect.bottom())
            path.lineTo(rect.left() + r, rect.bottom())
            path.quadTo(rect.left(), rect.bottom(),
                        rect.left(), rect.bottom() - r)
            path.closeSubpath()
            p.fillPath(path, QColor("#08080A"))
            p.setPen(QColor("#222226"))
            p.drawPath(path)
        return p

    # ---------------- positionnement ----------------
    def _target_rect(self, size):
        screen = self.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        return QRect(area.x() + (area.width() - size[0]) // 2, area.y(),
                     size[0], size[1])

    # ---------------- double etat ----------------
    def toggle(self):
        self.expand() if not self.expanded else self.collapse()

    def expand(self):
        if self.expanded:
            return
        self.expanded = True
        self._collapse_timer.stop()
        self.pill.hide()
        self.panel.show()
        self._animate(EXPANDED)
        self._maybe_fetch_weather()
        if self.mic is None:
            self.mic = MicLevelWorker(self)
            self.mic.level.connect(self.voice_tab.set_level)
            self.mic.start()

    def collapse(self):
        if not self.expanded:
            return
        self.expanded = False
        self.panel.hide()
        self.pill.show()
        self._animate(COMPACT)
        if self.mic is not None:
            self.mic.stop()
            self.mic = None

    def _animate(self, size):
        self.setMinimumSize(0, 0)
        self.setMaximumSize(16777215, 16777215)
        self._anim.stop()
        self._anim.setStartValue(self.geometry())
        self._anim.setEndValue(self._target_rect(size))
        self._anim.start()

    def _on_anim_done(self):
        self.setFixedSize(*(EXPANDED if self.expanded else COMPACT))

    def _select_tab(self, index, name):
        self.stack.setCurrentIndex(index)
        self.tab_title.setText(name)

    # ---------------- evenements souris ----------------
    def enterEvent(self, event):
        if not self.expanded:
            self.expand()

    def leaveEvent(self, event):
        if self.expanded:
            self._collapse_timer.start(500)

    def _auto_collapse(self):
        if self.expanded and not self.underMouse():
            self.collapse()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.collapse()
        super().keyPressEvent(event)

    def _pill_menu(self, pos):
        menu = QMenu(self)
        menu.addAction("Ouvrir NOVA", self.expand)
        menu.addSeparator()
        menu.addAction("Quitter NOVA", QApplication.instance().quit)
        menu.exec(self.pill.mapToGlobal(pos))

    # ---------------- workers -> interface ----------------
    def _on_stats(self, data):
        bat = data.get("battery")
        if bat is None:
            self.battery_lbl.setText("PC fixe")
        else:
            icon = "" if data.get("plugged") else ""
            self.battery_lbl.setText(icon + "{:.0f}%".format(bat))
            self.battery_lbl.setObjectName(
                "BatteryGreen" if (bat > 20 or data.get("plugged"))
                else "BatteryOrange")
            self.battery_lbl.setStyleSheet(self.battery_lbl.styleSheet())
        self.home_tab.update_stats(data)
        self.perf_tab.update_stats(data)

    def _set_city(self, city):
        self.storage.set("city", city)
        self._weather_done = False
        self._maybe_fetch_weather()

    def _maybe_fetch_weather(self):
        if self._weather_done:
            return
        self._weather_done = True
        city = str(self.storage.get("city", "Paris"))
        if self._weather_worker and self._weather_worker.isRunning():
            return
        self._weather_worker = WeatherWorker(city, self)
        self._weather_worker.updated.connect(self._on_weather)
        self._weather_worker.failed.connect(self._on_weather_fail)
        self._weather_worker.start()

    def _on_weather(self, data):
        self._weather_data = data
        self.weather_tab.update_weather(data)
        self.home_tab.update_weather(data)

    def _on_weather_fail(self, message):
        self.weather_tab.weather_failed(message)
        self.home_tab.weather_failed("Meteo indisponible")

    def _set_listening(self, on):
        self.pill_eyes.set_listening(on)
        self.head_eyes.set_listening(on)

    # ---------------- parametres ----------------
    def _open_settings(self):
        dlg = SettingsDialog(self.storage, self)
        if dlg.exec():
            self._set_city(dlg.city.text().strip() or "Paris")

    # ---------------- cycle de vie ----------------
    def closeEvent(self, event):
        self.hotkey.stop()
        self.stats.stop()
        if self.mic is not None:
            self.mic.stop()
        super().closeEvent(event)
