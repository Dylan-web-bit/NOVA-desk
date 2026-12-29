# ============================================================
# NOVA HUD - hud_window.py
# Fenetre principale, maquette "Desktop Island" (v4) :
# - Encoche fermee = POINT MINIMAL 24x12 collee au bord haut :
#   fond #05070C, bordure rgba(56,189,248,0.55), coins
#   inferieurs 999px (pilule), point bleu #38BDF8 8px avec
#   double lueur (0 0 8px + 0 0 14px). Au survol : halo plus
#   fort (0.7) + bord #38BDF8 (maquette : 28x14).
# - Tiroir ouvert : 560x288 COLLE au bord haut (pas de gap),
#   coins inferieurs 18px, bordure rgba(255,255,255,0.14),
#   ombre douce sous le panneau
# - Ouverture DYNAMIQUE au survol de la souris (et au clic,
#   ou Ctrl+Espace), animation 240 ms cubic-bezier(0.22,1,0.36,1)
#   (OutCubic), repli auto 0,2s apres sortie souris,
#   Ctrl+Espace global (deplie ou replie + des-epingle),
#   Epingler, parametres.
# - Encoche reduite = TOUT en pause : 0 % CPU en jeu.
# ============================================================
import json
import os

from PySide6.QtCore import (QEasingCurve, QEvent, QPropertyAnimation, QRect,
                            QPointF, QRectF, Qt, QTimer)
from PySide6.QtGui import (QBrush, QColor, QLinearGradient, QPainter,
                           QPainterPath, QPen, QRadialGradient)
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog,
                               QDialogButtonBox, QFormLayout, QLineEdit,
                               QMenu, QWidget)

from nova.budget_manager import BudgetManager
from nova.drawer import Drawer
from nova.rappel_manager import RappelManager
from nova.toast import RappelToast
from nova.theme import BG, QSS
from nova.win_tools import GlobalHotkey, MediaWorker, StatsWorker, WeatherWorker

COMPACT = (24, 12)        # point minimal ferme (maquette : 24x12)
PANEL_SIZE = (560, 288)   # tiroir ouvert colle au bord haut
EXPANDED = (560, 296)     # fenetre = tiroir + 8px d'ombre en bas
RADIUS = 999              # coins inferieurs pilule du point minimal
PANEL_RADIUS = 18         # coins inferieurs du tiroir
LEAVE_DELAY = 100         # repli auto 0,1 s apres sortie souris
NOTCH_EDGE = QColor(56, 189, 248, 140)     # rgba(56,189,248,0.55)
NOTCH_EDGE_HOVER = QColor("#38BDF8")
NOTCH_BG = QColor("#05070C")
PANEL_EDGE = QColor(255, 255, 255, 36)     # rgba(255,255,255,0.14)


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
    currency = str(data.get("currency") or "Ar")
    if currency in ("\\u20ac", "$"):
        currency = "EUR" if currency == "\\u20ac" else "USD"
    if currency not in ("Ar", "USD", "EUR"):
        currency = "Ar"
    return {"city": str(data.get("city") or "Antananarivo"),
            "currency": currency}


def save_settings(settings):
    try:
        with open(_settings_path(), "w", encoding="utf-8") as fh:
            json.dump(settings, fh, ensure_ascii=False, indent=2)
    except OSError:
        pass


class SettingsDialog(QDialog):
    """Ville meteo + devise par defaut du budget."""

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Parametres NOVA")
        self.setFixedWidth(300)
        form = QFormLayout(self)
        self.city_edit = QLineEdit(settings["city"])
        form.addRow("Ville meteo", self.city_edit)
        self.currency_box = QComboBox()
        self.currency_box.addItems(["Ar", "USD", "EUR"])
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
def _bottom_only_radius(path, rect, r):
    """Reconstruit le chemin avec coins inferieurs seulement (haut carres)."""
    out = QPainterPath()
    out.moveTo(rect.left(), rect.top())
    out.lineTo(rect.right(), rect.top())
    out.lineTo(rect.right(), rect.bottom() - r)
    out.quadTo(rect.right(), rect.bottom(), rect.right() - r, rect.bottom())
    out.lineTo(rect.left() + r, rect.bottom())
    out.quadTo(rect.left(), rect.bottom(), rect.left(), rect.bottom() - r)
    out.closeSubpath()
    return out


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
        self._media = MediaWorker(self)
        self._media.start()

        self.pill = QWidget(self)
        self.pill.setObjectName("Pill")
        self.pill.setFixedSize(*COMPACT)
        self.pill.setCursor(Qt.PointingHandCursor)
        self.pill.setToolTip("NOVA - survol, clic ou Ctrl+Espace")
        self.pill.setContextMenuPolicy(Qt.CustomContextMenu)
        self.pill.customContextMenuRequested.connect(self._pill_menu)
        self.pill.installEventFilter(self)

        # Rappels : sauvegardes sur disque, bulle en haut au centre.
        self.rappels = RappelManager()
        self.toast = RappelToast()
        self.toast.reporter.connect(
            lambda rid: self.rappels.reporter(rid))
        self.rappels.declenche.connect(self._montrer_rappel)

        self.drawer = Drawer(self.budget, self._media, self,
                             rappels=self.rappels)
        self.drawer.rappel_affiche.connect(self._montrer_rappel)
        self._media.updated.connect(self._on_media_state)
        self.drawer.setGeometry(0, 0, *PANEL_SIZE)
        self.drawer.hide()
        self.drawer.pin_changed.connect(self._set_pin)
        self.drawer.city_requested.connect(self._on_city_requested)
        self.drawer.closed.connect(self.collapse)
        # La croix du tiroir = fermer NOVA totalement (meme chemin
        # que "Quitter" du menu de la pilule : arret propre des
        # workers, du media, puis quit).
        self.drawer.quit_demande.connect(self._shutdown_quit)

        # ---------- animation ----------
        self._anim = QPropertyAnimation(self, b"geometry")
        self._anim.setDuration(240)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.finished.connect(self._on_anim_done)
        self._collapse_timer = QTimer(self)
        self._collapse_timer.setSingleShot(True)
        self._collapse_timer.timeout.connect(self._auto_collapse)

        self.setFixedSize(*COMPACT)
        self.setGeometry(self._target_rect(COMPACT))

        # ---------- workers (demarres seulement quand ouvert) ----------
        self._stats = None
        self._weather = None
        self._retired = []
        self.hotkey = GlobalHotkey(self, self.toggle)

        # Verification des rappels toutes les 20 s (un simple test de
        # date : negligeable, meme encoche reduite) + rappels manques
        # ou "a chaque demarrage" 2,5 s apres le lancement.
        self._rappel_timer = QTimer(self)
        self._rappel_timer.timeout.connect(self.rappels.verifier)
        self._rappel_timer.start(20000)
        QTimer.singleShot(2500, self.rappels.au_demarrage)

    def _montrer_rappel(self, charge):
        """Bulle sous l'encoche ; sous le tiroir s'il est ouvert."""
        y = EXPANDED[1] + 6 if self.expanded else 18
        self.toast.afficher(charge, y, self.screen())

    # ---------------- clic sur l'encoche ----------------
    def eventFilter(self, obj, event):
        if obj is self.pill and event.type() == QEvent.MouseButtonRelease \
                and event.button() == Qt.LeftButton:
            self.expand()
            return True
        return super().eventFilter(obj, event)

    # ---------------- peinture ----------------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()
        if self.expanded:
            panel_w, panel_h = PANEL_SIZE
            # ombre douce sous le panneau (0 12px 36px noir)
            strip = QRectF((panel_w - 120) / 2.0, panel_h - 2, 120, 9)
            grad = QLinearGradient(strip.left(), strip.top(),
                                   strip.left(), strip.bottom())
            grad.setColorAt(0.0, QColor(0, 0, 0, 150))
            grad.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(strip, grad)
            # panneau : coins INFERIEURS arrondis seulement, haut carre
            path = QPainterPath()
            f = QRectF(0.5, 0.0, panel_w - 1, panel_h - 1)
            r = PANEL_RADIUS
            path.moveTo(f.left(), f.top())
            path.lineTo(f.right(), f.top())
            path.lineTo(f.right(), f.bottom() - r)
            path.quadTo(f.right(), f.bottom(), f.right() - r, f.bottom())
            path.lineTo(f.left() + r, f.bottom())
            path.quadTo(f.left(), f.bottom(), f.left(), f.bottom() - r)
            path.closeSubpath()
            p.fillPath(path, QColor(BG))
            p.setPen(QPen(PANEL_EDGE, 1))
            p.drawPath(path)
        else:
            # point minimal : halo bleu (0 0 10px 0.45, survol 0 0 14px 0.7)
            hover = self.pill.underMouse()
            cx, cy = rect.center().x(), rect.center().y()
            grad = QRadialGradient(cx, cy, rect.width() * 1.4)
            grad.setColorAt(0.0, QColor(56, 189, 248, 180 if hover else 115))
            grad.setColorAt(0.45, QColor(56, 189, 248, 40 if hover else 24))
            grad.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(rect, grad)
            # pilule noire 24x12 (survol 28x14) : coins inferieurs 999px
            grow = 2 if hover else 0
            f = QRectF(-grow / 2.0, 0.0,
                       rect.width() + grow, rect.height() - 0.5 + grow / 2.0)
            path = QPainterPath()
            path.addRoundedRect(f, f.height() / 2.0, f.height() / 2.0)
            path = _bottom_only_radius(path, f, f.height() / 2.0)
            p.fillPath(path, NOTCH_BG)
            p.setPen(QPen(NOTCH_EDGE_HOVER if hover else NOTCH_EDGE, 1))
            p.drawPath(path)
            # point bleu #38BDF8 8px, double lueur
            dot_r = 4.0 + (0.5 if hover else 0.0)
            glow = QRadialGradient(cx, cy, dot_r * 2.4)
            glow.setColorAt(0.0, QColor(56, 189, 248, 210))
            glow.setColorAt(0.5, QColor(56, 189, 248, 90))
            glow.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(glow))
            p.drawEllipse(QPointF(cx, cy), dot_r * 2.4, dot_r * 2.4)
            p.setBrush(QColor("#38BDF8"))
            p.drawEllipse(QPointF(cx, cy), dot_r, dot_r)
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
            self.drawer.setGeometry(0, 0, *PANEL_SIZE)

    # ---------------- vie / pause des workers ----------------
    def _start_live(self):
        if self._stats is None:
            stats = StatsWorker(self)
            stats.updated.connect(self._on_stats)
            stats.finished.connect(self._retire_stats)
            stats.start()
            self._stats = stats
        self._maybe_fetch_weather()

    def _stop_live(self):
        if self._stats is not None:
            self._stats.stop()
            self._retired.append(self._stats)
            self._stats = None


    def _retire_stats(self):
        worker = self.sender()
        if worker in self._retired:
            self._retired.remove(worker)
        worker.deleteLater()

    # ---------------- donnees temps reel ----------------
    def _on_stats(self, data):
        self.drawer.perf_tab.update_stats(data)
        self.drawer.set_battery(data)

    def _on_media_state(self, data):
        self.drawer.voice_tab.update_media_state(data)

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
        # ouverture dynamique : la souris touche l'encoche -> ouverture
        self._collapse_timer.stop()
        if not self.expanded:
            self.expand()
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self.expanded and not self._pinned:
            self._collapse_timer.start(LEAVE_DELAY)
        self.update()
        super().leaveEvent(event)

    def _auto_collapse(self):
        # menu deroulant (liste des modes) ouvert : ne pas replier, on reessaie
        if self.expanded and QApplication.activePopupWidget() is not None:
            self._collapse_timer.start(LEAVE_DELAY)
            return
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
            try:
                worker.wait(2000)
            except RuntimeError:
                pass
        self._retired = []
        if self._media is not None:
            self._media.stop()
            try:
                self._media.wait(2000)
            except RuntimeError:
                pass
        QApplication.instance().quit()

    # ---------------- parametres ----------------
    def _open_settings(self):
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec_() == QDialog.Accepted:
            self.settings = dialog.values()
            save_settings(self.settings)
            self.budget.set_currency(self.settings["currency"])
            self.drawer.budget_tab.refresh()
            self.invalidate_weather()
            if self.expanded:
                self._maybe_fetch_weather()
