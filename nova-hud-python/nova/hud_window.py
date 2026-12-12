# ============================================================
# NOVA HUD - hud_window.py
# Fenetre principale, maquette "retro noir & bleu" :
# - Encoche fermee : 56x24 collee au bord haut, fond #05070C,
#   bordure #1E3A5F (survol #38BDF8), coins bas 10px
# - Tiroir ouvert : carte flottante 680x390, coins 24px,
#   fond #0A0A0C, bordure #242429, grande ombre (decollee du
#   bord haut, comme la maquette)
# - Animation 200 ms OutCubic, repli auto 0,2s apres sortie
#   souris, Ctrl+Espace global, Epingler, parametres.
# - Encoche reduite = TOUT en pause : 0 % CPU en jeu.
# ============================================================
import json
import os

from PySide6.QtCore import (QEasingCurve, QPropertyAnimation, QRect, QRectF,
                            Qt, QTimer)
from PySide6.QtGui import QColor, QPainter, QPainterPath, QRadialGradient
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog,
                               QDialogButtonBox, QFormLayout, QLineEdit,
                               QMenu, QVBoxLayout, QWidget)

from nova.budget_manager import BudgetManager
from nova.drawer import Drawer
from nova.eyes_widget import EyesWidget
from nova.theme import BG, NOTCH_BG, QSS
from nova.voice import MicLevelWorker
from nova.win_tools import GlobalHotkey, MediaWorker, StatsWorker, WeatherWorker

COMPACT = (56, 24)       # encoche fermee (maquette : min-w 54, h 24)
CARD_SIZE = (680, 390)   # carte flottante (maquette : max-w 680)
EXPANDED = (688, 404)    # fenetre = carte + marge d'ombre
RADIUS = 10              # coins inferieurs de l'encoche
PANEL_RADIUS = 24        # coins de la carte flottante
TOP_GAP = 8              # la carte ouverte "flotte" sous le bord haut
NOTCH_EDGE = QColor("#1E3A5F")
NOTCH_EDGE_HOVER = QColor("#38BDF8")
PANEL_EDGE = QColor("#242429")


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
        self._city_buttons = None

        # ---------- logique + tiroir ----------
        self.budget = BudgetManager()
        self.budget.set_currency(self.settings["currency"])
        self._media = MediaWorker(self)
        self._media.start()

        self.pill = QWidget(self)
        self.pill.setObjectName("Pill")
        self.pill.setFixedSize(*COMPACT)
        pill_lay = QVBoxLayout(self.pill)
        pill_lay.setContentsMargins(0, 1, 0, 0)
        self.pill_eyes = EyesWidget(30, 14)
        self.pill_eyes.setToolTip("NOVA - survol ou Ctrl+Espace")
        pill_lay.addWidget(self.pill_eyes, 0, Qt.AlignCenter)
        self.pill.setCursor(Qt.PointingHandCursor)
        self.pill.setContextMenuPolicy(Qt.CustomContextMenu)
        self.pill.customContextMenuRequested.connect(self._pill_menu)

        self.drawer = Drawer(self.budget, self._media, self)
        self.drawer.setGeometry(0, 0, *CARD_SIZE)
        self.drawer.hide()
        self.drawer.pin_changed.connect(self._set_pin)
        self.drawer.listening_changed.connect(self._set_listening)
        self.drawer.city_requested.connect(self._on_city_requested)
        self.drawer.closed.connect(self.collapse)

        # ---------- animation ----------
        self._anim = QPropertyAnimation(self, b"geometry")
        self._anim.setDuration(200)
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
            # grande ombre noire de la maquette (0 24px 70px)
            f = QRectF(rect)
            card = QRectF(0.5, 0.5, CARD_SIZE[0] - 1, CARD_SIZE[1] - 1)
            shadow = card.adjusted(4, 8, 4, 12)
            path_shadow = QPainterPath()
            path_shadow.addRoundedRect(shadow, PANEL_RADIUS + 4,
                                       PANEL_RADIUS + 4)
            p.fillPath(path_shadow, QColor(0, 0, 0, 150))
            # carte principale, coins arrondis sur les 4 angles
            path = QPainterPath()
            path.addRoundedRect(card, PANEL_RADIUS, PANEL_RADIUS)
            p.fillPath(path, QColor(BG))
            p.setPen(PANEL_EDGE)
            p.drawPath(path)
        else:
            # halo bleu discret autour de l'encoche
            grad = QRadialGradient(rect.center().x(), rect.center().y(),
                                   rect.width())
            grad.setColorAt(0.0, QColor(56, 189, 248, 70))
            grad.setColorAt(0.55, QColor(56, 189, 248, 18))
            grad.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(rect, grad)
            # encoche noire : coins inferieurs arrondis seulement
            path = QPainterPath()
            r = RADIUS
            f = QRectF(rect).adjusted(3, 0, -3, -1)
            path.moveTo(f.left(), f.top())
            path.lineTo(f.right(), f.top())
            path.lineTo(f.right(), f.bottom() - r)
            path.quadTo(f.right(), f.bottom(), f.right() - r, f.bottom())
            path.lineTo(f.left() + r, f.bottom())
            path.quadTo(f.left(), f.bottom(), f.left(), f.bottom() - r)
            path.closeSubpath()
            p.fillPath(path, QColor(NOTCH_BG))
            p.setPen(NOTCH_EDGE)
            p.drawPath(path)
        p.end()

    # ---------------- positionnement ----------------
    def _target_rect(self, size):
        screen = self.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        if size is COMPACT:
            y = area.y()
        else:
            y = area.y() + TOP_GAP
        return QRect(area.x() + (area.width() - size[0]) // 2, y,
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
        self._pinned = False
        self.drawer.pin_btn.set_checked(False)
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
        if self.expanded:
            self.drawer.setGeometry(0, 0, *CARD_SIZE)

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
        self.drawer.set_battery(data)

    def _on_level(self, level):
        self.pill_eyes.set_level(level)
        self.drawer.voice_tab.set_level(level)

    def _set_listening(self, on):
        self.pill_eyes.set_active(on)
        self.drawer.voice_tab.set_active(on)

    # ---------------- meteo ----------------
    def _fetch_weather(self, city, on_updated):
        if self._weather is not None:
            return
        worker = WeatherWorker(city, self)
        worker.updated.connect(on_updated)
        worker.failed.connect(self._weather_failed)
        worker.finished.connect(self._weather_done)
        worker.start()
        self._weather = worker

    def _maybe_fetch_weather(self):
        if self._weather_city is not None or self._weather is not None:
            return
        self._fetch_weather(self.settings["city"], self._on_weather)

    def _on_weather(self, data):
        self._weather_city = data.get("city")
        self.drawer.home_tab.update_weather(data)

    def _on_city_requested(self, city):
        self._weather_city = None
        self._fetch_weather(city, self._on_weather)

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
            self._collapse_timer.start(200)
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
        menu.addAction("Parametres (ville, devise)", self._open_settings)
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
