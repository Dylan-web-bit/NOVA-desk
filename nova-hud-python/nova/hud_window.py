# ============================================================
# NOVA HUD - hud_window.py
# Fenetre principale : encoche 140x36 <-> tiroir 680x310,
# always-on-top sans bordure, ancree en haut au centre,
# raccourci global Ctrl+Espace, bouton Epingler, parametres
# (ville + devise). Quand l'encoche est reduite, TOUT est
# en pause (animations, stats, micro) : zero impact en jeu.
# ============================================================
import json
import os

from PySide6.QtCore import (QEasingCurve, QRectF, QPropertyAnimation,
                            QRect, Qt, QTimer)
from PySide6.QtGui import QColor, QPainter, QPainterPath, QRadialGradient
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog,
                               QDialogButtonBox, QFormLayout, QLineEdit,
                               QMenu, QVBoxLayout, QWidget)

from nova.budget_manager import BudgetManager
from nova.drawer import Drawer
from nova.eyes_widget import EyesWidget
from nova.theme import ACCENT, BG, BORDER, QSS
from nova.voice import MicLevelWorker
from nova.win_tools import GlobalHotkey, MediaWorker, StatsWorker, WeatherWorker

COMPACT = (150, 38)      # encoche fermee
EXPANDED = (720, 340)    # tiroir ouvert
RADIUS = 28              # coins inferieurs de l'encoche (26..32)
PANEL_RADIUS = 28        # coins du tiroir ouvert
EDGE = QColor(56, 232, 176, 64)   # bordure rgba(56,232,176,0.25)


# ------------------------------------------------------------
# Parametres persistants (ville meteo + devise)
# ------------------------------------------------------------
def _settings_path():
    base = os.environ.get("LOCALAPPDATA")
    if base:
        folder = os.path.join(base, "NovaHud")
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            pass
        return os.path.join(folder, "settings.json")
    return os.path.join(os.path.expanduser("~"), ".nova_hud_settings.json")


def load_settings():
    try:
        with open(_settings_path(), "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        data = {}
    return {"city": str(data.get("city") or "Antananarivo"),
            "currency": str(data.get("currency") or "Ar")}


def save_settings(settings):
    try:
        with open(_settings_path(), "w", encoding="utf-8") as fh:
            json.dump(settings, fh, ensure_ascii=False, indent=2)
    except OSError:
        pass


class SettingsDialog(QDialog):
    """Ville meteo + devise du budget."""

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Parametres NOVA")
        self.setFixedWidth(300)
        form = QFormLayout(self)
        self.city_edit = QLineEdit(settings["city"])
        form.addRow("Ville meteo", self.city_edit)
        self.currency_box = QComboBox()
        self.currency_box.addItems(["Ar", "\u20ac", "$"])
        if settings["currency"] in ("Ar", "\u20ac", "$"):
            self.currency_box.setCurrentText(settings["currency"])
        form.addRow("Devise", self.currency_box)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self):
        return {"city": self.city_edit.text().strip() or "Antananarivo",
                "currency": self.currency_box.currentText()}


# ------------------------------------------------------------
# FENETRE PRINCIPALE
# ------------------------------------------------------------
class HudWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NOVA HUD")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(QSS)

        self.settings = load_settings()
        self.expanded = False
        self._pinned = False
        self._weather_city = None

        # ---------- logique + tiroir ----------
        self.budget = BudgetManager()
        self.budget.set_currency(self.settings["currency"])
        self.media = MediaWorker(self)
        self.media.start()

        self.pill = QWidget(self)
        self.pill.setObjectName("Pill")
        self.pill.setFixedSize(*COMPACT)
        pill_lay = QVBoxLayout(self.pill)
        pill_lay.setContentsMargins(0, 2, 0, 0)
        self.pill_eyes = EyesWidget(72, 22)
        self.pill_eyes.setToolTip("NOVA - survol ou Ctrl+Espace")
        pill_lay.addWidget(self.pill_eyes, 0, Qt.AlignCenter)
        self.pill.setCursor(Qt.PointingHandCursor)
        self.pill.setContextMenuPolicy(Qt.CustomContextMenu)
        self.pill.customContextMenuRequested.connect(self._pill_menu)

        self.drawer = Drawer(self.budget, self.media, self)
        self.drawer.hide()
        self.drawer.pin_changed.connect(self._set_pin)
        self.drawer.settings_requested.connect(self._open_settings)
        self.drawer.closed.connect(self.collapse)
        self.drawer.voice_tab.listening_changed.connect(self._set_listening)

        # ---------- animation ----------
        self._anim = QPropertyAnimation(self, b"geometry")
        self._anim.setDuration(280)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.finished.connect(self._on_anim_done)
        self._collapse_timer = QTimer(self)
        self._collapse_timer.setSingleShot(True)
        self._collapse_timer.timeout.connect(self._auto_collapse)

        self.setFixedSize(*COMPACT)
        self.setGeometry(self._target_rect(COMPACT))

        # ---------- workers (demarres seulement quand ouvert) ----------
        self._stats = None
        self._mic = None
        self._weather = None
        self._retired = []
        self.hotkey = GlobalHotkey(self, self.toggle)

    # ---------------- peinture ----------------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()
        if self.expanded:
            path = QPainterPath()
            path.addRoundedRect(QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5),
                                PANEL_RADIUS, PANEL_RADIUS)
            p.fillPath(path, QColor(BG))
            p.setPen(EDGE)
            p.drawPath(path)
        else:
            # halo cyan/gris discret autour de l'encoche
            grad = QRadialGradient(rect.center().x(), rect.center().y(),
                                   rect.width())
            grad.setColorAt(0.0, QColor(56, 232, 176, 40))
            grad.setColorAt(0.55, QColor(142, 142, 147, 14))
            grad.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(rect, grad)
            # encoche noire : coins inferieurs arrondis seulement
            path = QPainterPath()
            r = RADIUS
            f = QRectF(rect)
            path.moveTo(f.left(), f.top())
            path.lineTo(f.right(), f.top())
            path.lineTo(f.right(), f.bottom() - r)
            path.quadTo(f.right(), f.bottom(), f.right() - r, f.bottom())
            path.lineTo(f.left() + r, f.bottom())
            path.quadTo(f.left(), f.bottom(), f.left(), f.bottom() - r)
            path.closeSubpath()
            p.fillPath(path, QColor(BG))
            p.setPen(EDGE)
            p.drawPath(path)
        p.end()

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
        self.drawer.show()
        self._animate(EXPANDED)
        self._start_live()

    def collapse(self):
        if not self.expanded:
            return
        self.expanded = False
        self.drawer.hide()
        self.pill.show()
        self._animate(COMPACT)
        self._stop_live()

    def _animate(self, size):
        self.setMinimumSize(0, 0)
        self.setMaximumSize(16777215, 16777215)
        self._anim.stop()
        self._anim.setStartValue(self.geometry())
        self._anim.setEndValue(self._target_rect(size))
        self._anim.start()

    def _on_anim_done(self):
        self.setFixedSize(*(EXPANDED if self.expanded else COMPACT))

    # ---------------- vie / pause des workers ----------------
    def _start_live(self):
        if self._stats is None:
            stats = StatsWorker(self)
            stats.updated.connect(self._on_stats)
            stats.finished.connect(self._retire_stats)
            stats.start()
            self._stats = stats
        if self._mic is None:
            mic = MicLevelWorker(self)
            mic.level.connect(self._on_level)
            mic.finished.connect(self._retire_mic)
            mic.start()
            self._mic = mic
        else:
            self._mic.wake()
        self.pill_eyes.resume()
        self.drawer.head_eyes.resume()
        self.drawer.voice_tab.wave.resume()
        self._maybe_fetch_weather()

    def _stop_live(self):
        if self._stats is not None:
            self._stats.stop()
            self._retired.append(self._stats)
            self._stats = None
        if self._mic is not None:
            self._mic.stop()
            self._retired.append(self._mic)
            self._mic = None
        self.pill_eyes.pause()
        self.drawer.head_eyes.pause()
        self.drawer.voice_tab.wave.pause()

    def _retire_stats(self):
        worker = self.sender()
        if worker in self._retired:
            self._retired.remove(worker)
        worker.deleteLater()

    def _retire_mic(self):
        worker = self.sender()
        if worker in self._retired:
            self._retired.remove(worker)
        worker.deleteLater()

    # ---------------- donnees temps reel ----------------
    def _on_stats(self, data):
        self.drawer.perf_tab.update_stats(data)
        bat = data.get("battery")
        lbl = self.drawer.battery_lbl
        if bat is None:
            lbl.setText("")
            return
        plug = " sur secteur" if data.get("plugged") else ""
        lbl.setText("{:.0f}%{}".format(bat, plug))
        lbl.setObjectName("BatteryGreen" if bat >= 20 else "BatteryOrange")
        lbl.setStyleSheet("")

    def _on_level(self, level):
        self.pill_eyes.set_level(level)
        self.drawer.head_eyes.set_level(level)
        self.drawer.voice_tab.set_level(level)

    def _set_listening(self, on):
        self.pill_eyes.set_active(on)
        self.drawer.head_eyes.set_active(on)

    # ---------------- meteo ----------------
    def _maybe_fetch_weather(self):
        if self._weather_city is not None or self._weather is not None:
            return
        worker = WeatherWorker(self.settings["city"], self)
        worker.updated.connect(self._on_weather)
        worker.failed.connect(self._weather_failed)
        worker.finished.connect(self._weather_done)
        worker.start()
        self._weather = worker

    def _on_weather(self, data):
        self._weather_city = data.get("city")
        self.drawer.home_tab.update_weather(data)

    def _weather_failed(self, message):
        self.drawer.home_tab.weather_failed(message)

    def _weather_done(self):
        worker = self.sender()
        if worker in self._retired:
            self._retired.remove(worker)
        if self._weather is worker:
            self._weather = None
        worker.deleteLater()

    def invalidate_weather(self):
        self._weather_city = None
        self.drawer.home_tab.weather_failed("Meteo : ville modifiee")

    # ---------------- evenements souris / clavier ----------------
    def enterEvent(self, event):
        if not self.expanded:
            self.expand()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self.expanded and not self._pinned:
            self._collapse_timer.start(500)
        super().leaveEvent(event)

    def _auto_collapse(self):
        if self.expanded and not self._pinned and not self.underMouse():
            self.collapse()

    def _set_pin(self, pinned):
        self._pinned = pinned
        if pinned:
            self._collapse_timer.stop()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.collapse()
        super().keyPressEvent(event)

    # ---------------- menu de la pilule ----------------
    def _pill_menu(self, pos):
        menu = QMenu(self)
        menu.addAction("Ouvrir NOVA", self.expand)
        menu.addSeparator()
        menu.addAction("Quitter", self._shutdown_quit)
        menu.exec_(self.pill.mapToGlobal(pos))

    def _shutdown_quit(self):
        self._stop_live()
        for worker in list(self._retired):
            worker.wait(2000)
        if self._media is not None:
            self._media.stop()
            self._media.wait(2000)
        QApplication.instance().quit()

    # ---------------- parametres ----------------
    def _open_settings(self):
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec_() == QDialog.Accepted:
            self.settings = dialog.values()
            save_settings(self.settings)
            self.budget.set_currency(self.settings["currency"])
            self.invalidate_weather()
            if self.expanded:
                self._maybe_fetch_weather()
