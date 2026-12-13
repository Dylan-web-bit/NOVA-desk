# ============================================================
# NOVA HUD - drawer.py
# Tiroir deploye 560x288 COLLE au bord haut, copie exacte de
# la maquette "Desktop Island" (v4) :
# - Header : badge 2 points bleus | titre | sous-titre ;
#   batterie + epingle + fermer (pas de micro dans le header)
# - Home : HEURE LOCALE (clock mono 24px, ACTIF, Ctrl+Espace)
#   + METEO (TNR/PAR/TYO, temp orange, min/max, humidite)
# - Systeme : header "SYSTEM" + Zero Lag ORANGE, 3 anneaux
#   circulaires 48px CPU/RAM/DISK (remplissage conique orange
#   #FF6B2B, centre #141418, % mono), footer "Memoire vive"
#   + Go ; Mode Jeu + bouton "Liberer RAM" (boost_ram reel)
# - Media : "LECTEUR WINDOWS", 5 chips (Lecteur/VLC/YouTube/
#   Spotify/Autre), icone "note" 28x28, bouton "+ Audio"
#   (lecture locale QMediaPlayer), boutons RETRO
#   "|<< PREC / || PAUSE / SUIV >>|", VOL bleu mono ;
#   donnees reelles SMTC Windows + bips retro
# - Budget : saisie + entree, devise Ar/$/e (base Ariary),
#   courbe interactive : clic gauche = point, clic droit x2
#   = comparaison ; tendance >= -> En hausse
# - Etagere : grille 3 colonnes, drag & drop, Vider
# - NOVA : micro actif/coupe, onde 38 barres degradees,
#   reponse + tag d'action (BUDGET/MEDIA/Systeme/METEO/NOVA)
# - Dock : pilule #121216, boutons ronds 30px, active blanc
# ============================================================
import os
import subprocess
import sys

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter,
                           QPainterPath, QPen)
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QFrame,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QScrollArea,
                               QSlider, QStackedWidget, QVBoxLayout,
                               QWidget)

from nova.chloe import ChloeBrain, ChloeWorker
from nova.eyes_widget import NovaLogo
from nova.voice import VoiceWorker, WaveWidget
from nova.win_tools import boost_ram

try:
    from PySide6.QtCore import QUrl
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QSoundEffect
    _HAS_QTMULTIMEDIA = True
except Exception:
    _HAS_QTMULTIMEDIA = False

BLUE = "#38BDF8"
GREEN = "#38E8B0"
ORANGE = "#FF6B2B"
MUTED_HEX = "#8E8E93"
CARD_BG = "#141418"
CARD_BORDER = "#242429"
OLED = "#0A0A0C"

# (cle, titre header, sous-titre header)
TABS = [
    ("home",   "Home",     "Heure locale & M\u00e9t\u00e9o"),
    ("perf",   "Syst\u00e8me", "Performance CPU & RAM"),
    ("media",  "M\u00e9dia",   "Lecteur Multim\u00e9dia"),
    ("budget", "Budget",   "Courbe & Convertisseur"),
    ("shelf",  "\u00c9tag\u00e8re", "D\u00e9p\u00f4t rapide de fichiers"),
    ("voice",  "NOVA",     "Assistant Vocal & Texte"),
]

# Taux de conversion, base Ariary (maquette : 4650 Ar = 1 $)
RATES_FROM_AR = {"Ar": 1.0, "USD": 1.0 / 4650.0, "EUR": 1.0 / 5050.0}
TO_AR = {"Ar": 1.0, "USD": 4650.0, "EUR": 5050.0}
CURRENCY_LABELS = [("Ar", "Ar"), ("USD", "$"), ("EUR", "\u20ac")]

WEEKDAYS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi",
               "samedi", "dimanche"]
MONTHS_FR = ["janvier", "f\u00e9vrier", "mars", "avril", "mai", "juin",
             "juillet", "ao\u00fbt", "septembre", "octobre", "novembre",
             "d\u00e9cembre"]


def format_money_ar(val_ar, currency):
    """Affiche une valeur stockee en Ariary dans la devise choisie."""
    val_ar = float(val_ar)
    v = val_ar * RATES_FROM_AR.get(currency, 1.0)
    if currency == "Ar":
        txt = "{:,.0f}".format(round(v)).replace(",", " ")
        return txt + " Ar"
    sym = "$" if currency == "USD" else "\u20ac"
    return "{:.2f}".format(v) + " " + sym


def _hsep():
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet("background:rgba(255,255,255,15); border:none;")
    return line


def _card(margins=(12, 10, 12, 10)):
    card = QFrame()
    card.setObjectName("Card")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(*margins)
    lay.setSpacing(4)
    return card, lay


# ============================================================
# WIDGETS DESSINES
# ============================================================
class BatteryIcon(QWidget):
    """Mini batterie du header : contour blanc/40, remplissage."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(16, 10)
        self._pct = None
        self._plugged = False

    def set_battery(self, pct, plugged=False):
        self._pct = pct
        self._plugged = plugged
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(255, 255, 255, 102), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, 12, 9), 2, 2)
        p.fillRect(13, 3, 2, 4, QColor(255, 255, 255, 102))
        if self._pct is not None:
            p.setPen(Qt.NoPen)
            color = QColor(GREEN)
            if self._pct < 20 and not self._plugged:
                color = QColor(ORANGE)
            p.setBrush(color)
            w = 10 * max(0, min(100, self._pct)) / 100.0
            p.drawRoundedRect(QRectF(2, 2, w, 6), 1, 1)
        p.end()


class HeaderBtn(QWidget):
    """Petit bouton carre du header (epingle / fermer)."""

    clicked = Signal()
    toggled = Signal(bool)

    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.setFixedSize(20, 20)
        self.setCursor(Qt.PointingHandCursor)
        self._hover = False
        self._checked = False

    def set_checked(self, on):
        self._checked = bool(on)
        self.update()

    def isChecked(self):
        return self._checked

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self.kind == "pin":
                self._checked = not self._checked
                self.toggled.emit(self._checked)
            self.clicked.emit()
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self._hover or (self.kind == "pin" and self._checked):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 26))
            p.drawRoundedRect(QRectF(0.5, 0.5, 19, 19), 5, 5)
        if self.kind == "pin":
            color = QColor(BLUE) if self._checked else QColor(MUTED_HEX)
        else:
            color = QColor("#FFFFFF") if self._hover else QColor(MUTED_HEX)
        pen = QPen(color, 1.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        if self.kind == "close":
            p.drawLine(7, 7, 13, 13)
            p.drawLine(13, 7, 7, 13)
        else:
            p.drawLine(10, 11, 10, 15)
            head = QPainterPath()
            head.moveTo(7.5, 8.0)
            head.lineTo(12.5, 8.0)
            head.lineTo(12.5, 10.0)
            head.lineTo(13.5, 11.5)
            head.lineTo(6.5, 11.5)
            head.lineTo(7.5, 10.0)
            head.closeSubpath()
            p.drawPath(head)
        p.end()


def _dock_icon_path(key):
    """Icones du dock en coordonnees 24x24 (style SVG stroke)."""
    path = QPainterPath()
    if key == "home":
        path.moveTo(3, 10.5)
        path.lineTo(12, 3)
        path.lineTo(21, 10.5)
        path.lineTo(21, 20)
        path.lineTo(15, 20)
        path.lineTo(15, 14)
        path.lineTo(9, 14)
        path.lineTo(9, 20)
        path.lineTo(3, 20)
        path.closeSubpath()
    elif key == "perf":
        path.addRoundedRect(QRectF(7, 7, 10, 10), 2, 2)
        for x in (9, 15):
            path.moveTo(x, 2)
            path.lineTo(x, 5)
            path.moveTo(x, 19)
            path.lineTo(x, 22)
        for y in (9, 15):
            path.moveTo(2, y)
            path.lineTo(5, y)
            path.moveTo(19, y)
            path.lineTo(22, y)
    elif key == "media":
        path.moveTo(9, 18)
        path.lineTo(9, 5)
        path.lineTo(21, 3)
        path.lineTo(21, 16)
        path.addEllipse(QRectF(3, 15, 6, 6))
        path.addEllipse(QRectF(15, 13, 6, 6))
    elif key == "budget":
        path.moveTo(3, 17)
        path.lineTo(9, 11)
        path.lineTo(13, 15)
        path.lineTo(21, 7)
        path.moveTo(17, 7)
        path.lineTo(21, 7)
        path.lineTo(21, 11)
    elif key == "shelf":
        path.moveTo(3, 9)
        path.lineTo(3, 19)
        path.lineTo(21, 19)
        path.lineTo(21, 9)
        path.moveTo(3, 9)
        path.lineTo(3, 7)
        path.arcTo(QRectF(3, 5, 4, 4), 180, -90)
        path.lineTo(9, 7)
        path.lineTo(11, 9)
        path.lineTo(19, 9)
        path.arcTo(QRectF(19, 7, 2, 2), -90, 90)
    else:
        path.addRoundedRect(QRectF(9, 2, 6, 11), 3, 3)
        path.moveTo(5, 11)
        path.arcTo(QRectF(5, 4, 14, 14), 180, 180)
        path.moveTo(12, 18)
        path.lineTo(12, 22)
    return path


class DockButton(QWidget):
    """Pastille ronde 30px : inactive grise, active fond blanc."""

    clicked = Signal()

    def __init__(self, key, tooltip, parent=None):
        super().__init__(parent)
        self.key = key
        self._active = False
        self._hover = False
        self.setToolTip(tooltip)
        self.setFixedSize(30, 30)
        self.setCursor(Qt.PointingHandCursor)

    def set_active(self, on):
        self._active = bool(on)
        self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(1, 1, 28, 28)
        if self._active:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#FFFFFF"))
            p.drawEllipse(rect)
            color = QColor(OLED)
        elif self._hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 20))
            p.drawEllipse(rect)
            color = QColor("#FFFFFF")
        else:
            color = QColor(MUTED_HEX)
        pen = QPen(color, 2.0)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.save()
        p.translate(8, 8)
        p.scale(14.0 / 24.0, 14.0 / 24.0)
        p.drawPath(_dock_icon_path(self.key))
        p.restore()
        p.end()


class TogglePill(QWidget):
    """Interrupteur 32x18 : eteint gris, allume orange (maquette)."""

    toggled = Signal(bool)

    def __init__(self, on=True, parent=None):
        super().__init__(parent)
        self._on = bool(on)
        self.setFixedSize(32, 18)
        self.setCursor(Qt.PointingHandCursor)

    def is_on(self):
        return self._on

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._on = not self._on
            self.update()
            self.toggled.emit(self._on)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ORANGE) if self._on else QColor("#2A2A32"))
        p.drawRoundedRect(QRectF(0, 0, 32, 18), 9, 9)
        p.setBrush(QColor("#FFFFFF"))
        x = 16.0 if self._on else 2.0
        p.drawEllipse(QRectF(x, 2, 14, 14))
        p.end()


# ============================================================
# ONGLET 1 : HOME & METEO
# ============================================================
CITY_BUTTONS = [("TNR", "Tananarive", "Antananarivo"),
                ("PAR", "Paris", "Paris"),
                ("TYO", "Tokyo", "Tokyo")]


class HomeTab(QWidget):
    city_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        # ---------- carte gauche : heure locale ----------
        left, lay = _card((12, 10, 12, 10))
        top = QHBoxLayout()
        top.setSpacing(4)
        lbl = QLabel("HEURE LOCALE")
        lbl.setObjectName("CardLabel")
        top.addWidget(lbl)
        top.addStretch(1)
        badge = QLabel("ACTIF")
        badge.setObjectName("BadgeGreen")
        top.addWidget(badge)
        lay.addLayout(top)

        self.clock = QLabel("--:--:--")
        self.clock.setObjectName("MonoClock")
        lay.addWidget(self.clock)
        self.date_lbl = QLabel("")
        self.date_lbl.setObjectName("Muted")
        lay.addWidget(self.date_lbl)
        lay.addStretch(1)

        lay.addWidget(_hsep())
        foot = QHBoxLayout()
        f1 = QLabel("Repli auto souris : 0,2s")
        f1.setObjectName("Tiny")
        f2 = QLabel("Ctrl+Espace")
        f2.setObjectName("MonoGreen")
        foot.addWidget(f1)
        foot.addStretch(1)
        foot.addWidget(f2)
        lay.addLayout(foot)
        grid.addWidget(left, 0, 0)

        # ---------- carte droite : meteo ----------
        right, mlay = _card((12, 10, 12, 10))
        mtop = QHBoxLayout()
        mtop.setSpacing(4)
        mcol = QVBoxLayout()
        mcol.setSpacing(0)
        mlbl = QLabel("M\u00c9T\u00c9O")
        mlbl.setObjectName("CardLabel")
        self.city_lbl = QLabel("Tananarive")
        self.city_lbl.setStyleSheet(
            "font-size:12px; font-weight:600; color:#FFFFFF;")
        mcol.addWidget(mlbl)
        mcol.addWidget(self.city_lbl)
        mtop.addLayout(mcol)
        mtop.addStretch(1)
        self._city_group = QButtonGroup(self)
        self._city_buttons = {}
        for code, _disp, _full in CITY_BUTTONS:
            b = QPushButton(code)
            b.setObjectName("CityBtn")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(18)
            self._city_group.addButton(b)
            self._city_buttons[code] = b
            b.clicked.connect(lambda _=False, c=code: self._set_city(c))
            mtop.addWidget(b)
        self._city_buttons["TNR"].setChecked(True)
        self._style_city_buttons()
        mlay.addLayout(mtop)

        mid = QHBoxLayout()
        mid.setSpacing(6)
        tcol = QVBoxLayout()
        tcol.setSpacing(0)
        self.temp_lbl = QLabel("--")
        self.temp_lbl.setObjectName("MonoTemp")
        self.desc_lbl = QLabel("Chargement...")
        self.desc_lbl.setObjectName("Muted")
        tcol.addWidget(self.temp_lbl)
        tcol.addWidget(self.desc_lbl)
        mid.addLayout(tcol)
        mid.addStretch(1)
        icon_box = QFrame()
        icon_box.setFixedSize(36, 36)
        icon_box.setStyleSheet(
            "background:#2A1D17; border:1px solid rgba(255,107,43,77);"
            "border-radius:12px;")
        ib_lay = QVBoxLayout(icon_box)
        ib_lay.setContentsMargins(0, 0, 0, 0)
        self.icon_lbl = QLabel("\U0001F324")
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setStyleSheet("font-size:16px; border:none;")
        ib_lay.addWidget(self.icon_lbl)
        mid.addWidget(icon_box, 0, Qt.AlignVCenter)
        mlay.addLayout(mid)
        mlay.addStretch(1)

        mlay.addWidget(_hsep())
        mfoot = QHBoxLayout()
        self.minmax_lbl = QLabel("Min / Max : --")
        self.minmax_lbl.setObjectName("Tiny")
        self.hum_lbl = QLabel("Humidit\u00e9 --")
        self.hum_lbl.setObjectName("Tiny")
        mfoot.addWidget(self.minmax_lbl)
        mfoot.addStretch(1)
        mfoot.addWidget(self.hum_lbl)
        mlay.addLayout(mfoot)
        grid.addWidget(right, 0, 1)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()
        self._weather_text = "Meteo indisponible"

    # ---------------- horloge ----------------
    def _tick(self):
        import datetime
        now = datetime.datetime.now()
        self.clock.setText(now.strftime("%H:%M:%S"))
        wd = WEEKDAYS_FR[now.weekday()]
        mo = MONTHS_FR[now.month - 1]
        self.date_lbl.setText(
            "{}, {} {} {}".format(wd, now.day, mo, now.year))

    # ---------------- villes ----------------
    def _style_city_buttons(self):
        for code, b in self._city_buttons.items():
            if b.isChecked():
                b.setStyleSheet(
                    "QPushButton { background:rgba(255,255,255,26);"
                    " color:#FFFFFF; border:1px solid rgba(255,255,255,51);"
                    " border-radius:4px; padding:0 6px; font-size:10px;"
                    " font-family:'JetBrains Mono','Consolas',monospace; }")
            else:
                b.setStyleSheet(
                    "QPushButton { background:transparent; color:#8E8E93;"
                    " border:none; border-radius:4px; padding:0 6px;"
                    " font-size:10px;"
                    " font-family:'JetBrains Mono','Consolas',monospace; }"
                    "QPushButton:hover { color:#FFFFFF; }")

    def _set_city(self, code):
        self._style_city_buttons()
        for c, disp, full in CITY_BUTTONS:
            if c == code:
                self.city_lbl.setText(disp)
                self.city_requested.emit(full)
                self.desc_lbl.setText("Chargement...")

    # ---------------- meteo reelle ----------------
    def update_weather(self, data):
        temp = data.get("temp")
        if temp is not None:
            self.temp_lbl.setText("{:.0f}\u00b0C".format(temp))
        desc = str(data.get("desc") or "--")
        self.desc_lbl.setText(desc)
        self.icon_lbl.setText(str(data.get("icon") or "\U0001F324"))
        tmin, tmax = data.get("tmin"), data.get("tmax")
        if tmin is not None and tmax is not None:
            self.minmax_lbl.setText("Min / Max : {:.0f}\u00b0 / {:.0f}\u00b0"
                                    .format(tmin, tmax))
        hum = data.get("humidity")
        if hum is not None:
            self.hum_lbl.setText("Humidit\u00e9 {:.0f}%".format(hum))
        if data.get("city"):
            self._weather_text = "{} : {} ({})".format(
                data["city"], self.temp_lbl.text(), desc)

    def weather_failed(self, message):
        self.desc_lbl.setText(message)
        self._weather_text = "Meteo : " + message

    def weather_summary(self):
        return self._weather_text


# ============================================================
# ONGLET 2 : PERFORMANCE SYSTEME
# ============================================================
class SysRing(QWidget):
    """Anneau 48px de la maquette (.sys-ring) :
    - piste #242429, remplissage conique orange #FF6B2B depuis
      le haut, sens horaire (conic-gradient)
    - disque interne #141418 36px, % en mono 11px gras blanc."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(48, 48)
        self._pct = 0

    def set_value(self, pct):
        self._pct = max(0, min(100, int(round(pct))))
        self.update()

    def value(self):
        return self._pct

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#242429"))
        p.drawEllipse(QRectF(0.5, 0.5, 47, 47))
        if self._pct > 0:
            p.setBrush(QColor("#FF6B2B"))
            p.drawPie(QRectF(1.5, 1.5, 45, 45), 90 * 16,
                      int(-self._pct * 360 * 16 / 100.0))
        p.setBrush(QColor("#141418"))
        p.drawEllipse(QRectF(6, 6, 36, 36))
        p.setPen(QPen(QColor("#FFFFFF")))
        f = QFont("JetBrains Mono")
        f.setPixelSize(11)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(0, 0, 48, 48), Qt.AlignCenter,
                   "{}%".format(self._pct))
        p.end()


class PerfTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)
        grid.setColumnStretch(0, 7)
        grid.setColumnStretch(1, 5)

        # ---------- carte gauche : anneaux SYSTEM ----------
        left, lay = _card((12, 10, 12, 10))
        head = QHBoxLayout()
        t = QLabel("\u2699 SYSTEM")
        t.setObjectName("CardLabel")
        zl = QLabel("Z\u00e9ro Lag")
        zl.setObjectName("MonoOrange")
        self.zero_lag_lbl = zl
        head.addWidget(t)
        head.addStretch(1)
        head.addWidget(zl)
        lay.addLayout(head)

        rings = QHBoxLayout()
        rings.setSpacing(8)
        self.cpu_ring = SysRing()
        self.ram_ring = SysRing()
        self.disk_ring = SysRing()
        for name, ring in (("CPU", self.cpu_ring),
                           ("RAM", self.ram_ring),
                           ("DISK", self.disk_ring)):
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(ring, 0, Qt.AlignHCenter)
            lbl = QLabel(name)
            lbl.setObjectName("RingLabel")
            lbl.setAlignment(Qt.AlignCenter)
            col.addWidget(lbl)
            rings.addLayout(col)
        lay.addStretch(1)
        lay.addLayout(rings)
        lay.addStretch(1)

        lay.addWidget(_hsep())
        foot = QHBoxLayout()
        f1 = QLabel("M\u00e9moire vive")
        f1.setObjectName("Tiny")
        self.ram_detail = QLabel("-- / -- Go")
        self.ram_detail.setObjectName("MonoWhite")
        foot.addWidget(f1)
        foot.addStretch(1)
        foot.addWidget(self.ram_detail)
        lay.addLayout(foot)
        grid.addWidget(left, 0, 0)

        # ---------- carte droite : mode jeu ----------
        right, rlay = _card((12, 10, 12, 10))
        gt = QLabel("Mode Jeu")
        gt.setStyleSheet("font-size:12px; font-weight:500; color:#FFFFFF;")
        rlay.addWidget(gt)
        desc = QLabel("Pause les animations quand NOVA est repli\u00e9 pour "
                      "garder vos FPS au maximum.")
        desc.setObjectName("Muted")
        desc.setWordWrap(True)
        rlay.addWidget(desc)
        rlay.addStretch(1)

        box = QFrame()
        box.setStyleSheet(
            "QFrame { background:#0A0A0C; border:1px solid rgba(255,255,255,26);"
            " border-radius:8px; }")
        bl = QHBoxLayout(box)
        bl.setContentsMargins(8, 5, 8, 5)
        blbl = QLabel("Optimisation")
        blbl.setStyleSheet("font-size:11px; color:#FFFFFF; border:none;")
        bl.addWidget(blbl)
        bl.addStretch(1)
        self.game_toggle = TogglePill(on=True)
        bl.addWidget(self.game_toggle)
        rlay.addWidget(box)

        self.boost_btn = QPushButton("\u26a1 Lib\u00e9rer RAM")
        self.boost_btn.setObjectName("BoostBtn")
        self.boost_btn.setCursor(Qt.PointingHandCursor)
        self.boost_btn.clicked.connect(self._boost)
        rlay.addWidget(self.boost_btn)

        self.boost_info = QLabel("")
        self.boost_info.setObjectName("Tiny")
        rlay.addWidget(self.boost_info)
        grid.addWidget(right, 0, 1)

        self._last = None

    def _boost(self):
        freed = None
        try:
            freed = boost_ram()
        except Exception:
            freed = None
        text = "RAM lib\u00e9r\u00e9e \u2713"
        if isinstance(freed, int) and freed > 0:
            text = "RAM lib\u00e9r\u00e9e : {} processus optimis\u00e9s \u2713".format(freed)
        self.boost_info.setText(text)
        QTimer.singleShot(4000, lambda: self.boost_info.setText(""))
        if self._last:
            self.update_stats(self._last)

    def update_stats(self, data):
        self._last = data
        cpu = data.get("cpu")
        if cpu is not None:
            self.cpu_ring.set_value(cpu)
        ram = data.get("ram_gb")
        total = data.get("ram_total_gb")
        if ram is not None and total:
            self.ram_ring.set_value(ram / float(total) * 100)
            self.ram_detail.setText("{:.1f} / {:.1f} Go".format(ram, total))
        disk = data.get("disk")
        if disk is not None:
            self.disk_ring.set_value(disk)


# ============================================================
# ONGLET 3 : LECTEUR MULTIMEDIA UNIVERSEL
# ============================================================
class NoteIcon(QWidget):
    """Icone 28x28 de la maquette : box #101926, bordure
    #38BDF8/30, caractere 'note' mono bleu."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(28, 28)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(56, 189, 248, 77), 1))
        p.setBrush(QColor("#101926"))
        p.drawRoundedRect(QRectF(0.5, 0.5, 27, 27), 6, 6)
        p.setPen(QPen(QColor(BLUE)))
        f = QFont("JetBrains Mono")
        f.setPixelSize(12)
        p.setFont(f)
        p.drawText(QRectF(0, 0, 28, 28), Qt.AlignCenter, "\u266a")
        p.end()


class ProgressSlider(QWidget):
    """Barre de progression 6px, cliquable pour deplacer le curseur."""

    seek_requested = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(6)
        self.setCursor(Qt.PointingHandCursor)
        self._ratio = 0.0

    def set_ratio(self, ratio):
        self._ratio = max(0.0, min(1.0, float(ratio)))
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.width() > 0:
            ratio = event.position().x() / float(self.width())
            self.set_ratio(ratio)
            self.seek_requested.emit(self._ratio)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1F242D"))
        p.drawRoundedRect(QRectF(0, 0, self.width(), 6), 3, 3)
        if self._ratio > 0:
            p.setBrush(QColor(BLUE))
            p.drawRoundedRect(
                QRectF(0, 0, max(6.0, self.width() * self._ratio), 6), 3, 3)
        p.end()


MEDIA_APPS = [("Lecteur Multim\u00e9dia", "Lecteur Multim\u00e9dia"),
              ("VLC", "VLC"),
              ("YouTube", "YouTube"),
              ("Spotify", "Spotify"),
              ("Autre", "Groove / Autre")]

MEDIA_DEMO = {
    "Lecteur Multim\u00e9dia": ("\u9759 \u306e Static",
                               "Lecteur Multim\u00e9dia Windows", "2:29"),
    "VLC": ("Lecture Vid\u00e9o / Audio VLC", "VLC Media Player", "3:34"),
    "YouTube": ("Flux Vid\u00e9o YouTube", "Navigateur \u00b7 YouTube", "3:05"),
    "Spotify": ("Lecture Continue", "Spotify Desktop", "3:18"),
    "Groove / Autre": ("Playlist Locale", "Lecteur Audio Syst\u00e8me", "2:52"),
}

# Frequences des bips retro par source (maquette : notes[].notes)
MEDIA_NOTES = {
    "Lecteur Multim\u00e9dia": [261.63, 329.63, 392.00, 523.25],
    "VLC": [220.00, 277.18, 329.63, 440.00],
    "YouTube": [293.66, 369.99, 440.00, 587.33],
    "Spotify": [246.94, 293.66, 392.00, 493.88],
    "Groove / Autre": [196.00, 246.94, 293.66, 392.00],
}


class RetroBeep(object):
    """Bips retro de la maquette (playRetroNote : oscillateur
    triangle WebAudio, gain ~ volume x 0.055). Les WAV sont
    generes une fois dans le dossier temporaire puis joues via
    QSoundEffect. Silencieux si QtMultimedia est absent."""

    _effects = {}

    @classmethod
    def play(cls, freq, duration=0.12, volume=1.0):
        if not _HAS_QTMULTIMEDIA or volume <= 0:
            return
        try:
            path = cls._wav(freq, duration)
            effect = cls._effects.get(path)
            if effect is None:
                effect = QSoundEffect()
                effect.setSource(QUrl.fromLocalFile(path))
                effect.setVolume(min(1.0, 0.45 * max(0.0, volume)))
                cls._effects[path] = effect
            effect.play()
        except Exception:
            pass

    @staticmethod
    def _wav(freq, duration):
        import math
        import struct
        import tempfile
        import wave

        folder = os.path.join(tempfile.gettempdir(), "nova_retro_beeps")
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            folder = tempfile.gettempdir()
        path = os.path.join(folder, "beep_{}_{}.wav".format(
            int(freq * 10), int(duration * 1000)))
        if os.path.exists(path):
            return path
        rate = 22050
        n = max(1, int(rate * duration))
        frames = bytearray()
        fade = max(1, int(rate * 0.01))
        for i in range(n):
            t = i / float(rate)
            phase = (t * freq) % 1.0
            tri = 4.0 * abs(phase - 0.5) - 1.0
            env = min(1.0, i / float(fade)) * \
                max(0.0, 1.0 - t / duration) ** 1.5
            frames += struct.pack("<h", int(tri * env * 22000))
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(bytes(frames))
        return path


class MediaTab(QWidget):
    def __init__(self, media, parent=None):
        super().__init__(parent)
        self._media = media
        self._position = 0.0
        self._duration = 149.0
        self._playing = True
        self._volume = 100
        self._suppress_volume = False
        self._smtc_seen = False
        self._local_active = False
        self._player = None
        self._audio_out = None
        title, artist, dur = MEDIA_DEMO["Lecteur Multim\u00e9dia"]

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        card, cl = _card((12, 10, 12, 10))
        lay.addWidget(card)

        # --- ligne 1 : LECTEUR WINDOWS + source + statut ---
        top = QHBoxLayout()
        top.setSpacing(6)
        lbl = QLabel("LECTEUR WINDOWS")
        lbl.setObjectName("CardLabel")
        top.addWidget(lbl)
        self.source_pill = QLabel("Lecteur Multim\u00e9dia")
        self.source_pill.setObjectName("SourcePill")
        top.addWidget(self.source_pill)
        top.addStretch(1)
        self.status_badge = QLabel("EN LECTURE")
        self.status_badge.setObjectName("MediaBadgeGreen")
        top.addWidget(self.status_badge)
        cl.addLayout(top)

        # --- ligne 2 : 5 chips logiciels ---
        chips = QHBoxLayout()
        chips.setSpacing(6)
        clbl = QLabel("Logiciels :")
        clbl.setObjectName("Muted")
        chips.addWidget(clbl)
        self._chip_group = QButtonGroup(self)
        self._chips = {}
        for display, source in MEDIA_APPS:
            b = QPushButton(display)
            b.setObjectName("ChipBtn")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self._chip_group.addButton(b)
            b.clicked.connect(
                lambda _=False, s=source: self._select_app(s))
            self._chips[source] = b
            chips.addWidget(b)
        self._chips["Lecteur Multim\u00e9dia"].setChecked(True)
        self._style_chips()
        chips.addStretch(1)
        cl.addLayout(chips)

        # --- ligne 3 : icone note + titre/artiste + Audio ---
        mid = QHBoxLayout()
        mid.setSpacing(8)
        mid.addWidget(NoteIcon(), 0, Qt.AlignVCenter)
        tcol = QVBoxLayout()
        tcol.setSpacing(0)
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet(
            "font-size:12px; font-weight:600; color:#FFFFFF;")
        self.artist_lbl = QLabel(artist)
        self.artist_lbl.setObjectName("Muted")
        tcol.addWidget(self.title_lbl)
        tcol.addWidget(self.artist_lbl)
        mid.addLayout(tcol, 1)
        self.audio_btn = QPushButton("+ Audio")
        self.audio_btn.setObjectName("AudioBtn")
        self.audio_btn.setCursor(Qt.PointingHandCursor)
        if _HAS_QTMULTIMEDIA:
            self.audio_btn.setToolTip(
                "Lire un fichier audio/vid\u00e9o local dans NOVA")
        else:
            self.audio_btn.setToolTip(
                "Lecture locale indisponible (QtMultimedia absent) : "
                "le titre sera affich\u00e9 sans son")
        self.audio_btn.clicked.connect(self._pick_local_audio)
        mid.addWidget(self.audio_btn, 0, Qt.AlignVCenter)
        cl.addLayout(mid)

        # --- ligne 4 : progression + temps ---
        self.progress = ProgressSlider()
        self.progress.seek_requested.connect(self._on_seek)
        cl.addWidget(self.progress)
        times = QHBoxLayout()
        self.current_lbl = QLabel("0:00")
        self.duration_lbl = QLabel(dur)
        for w in (self.current_lbl, self.duration_lbl):
            w.setObjectName("MonoTiny")
        times.addWidget(self.current_lbl)
        times.addStretch(1)
        times.addWidget(self.duration_lbl)
        cl.addLayout(times)

        # --- ligne 5 : controles RETRO + volume ---
        cl.addWidget(_hsep())
        ctrl = QHBoxLayout()
        ctrl.setSpacing(6)
        self.prev_btn = QPushButton("|<<  PR\u00c9C")
        self.play_btn = QPushButton("||  PAUSE")
        self.next_btn = QPushButton("SUIV  >>|")
        for b in (self.prev_btn, self.play_btn, self.next_btn):
            b.setObjectName("RetroBtn")
            b.setCursor(Qt.PointingHandCursor)
        self.prev_btn.clicked.connect(self._media.prev_track)
        self.play_btn.clicked.connect(self._toggle_play)
        self.next_btn.clicked.connect(self._media.next_track)
        ctrl.addWidget(self.prev_btn)
        ctrl.addWidget(self.play_btn)
        ctrl.addWidget(self.next_btn)
        ctrl.addStretch(1)
        self.vol_icon = QLabel("VOL")
        self.vol_icon.setObjectName("VolIcon")
        ctrl.addWidget(self.vol_icon)
        self.volume = QSlider(Qt.Horizontal)
        self.volume.setFixedWidth(64)
        self.volume.setRange(0, 100)
        self.volume.setValue(100)
        self.volume.valueChanged.connect(self._on_volume_moved)
        self.volume.sliderReleased.connect(self._on_volume_applied)
        ctrl.addWidget(self.volume)
        self.volume_lbl = QLabel("100%")
        self.volume_lbl.setObjectName("MonoTiny")
        ctrl.addWidget(self.volume_lbl)
        cl.addLayout(ctrl)
        self._sync_play_pause_ui()

    # ---------------- chips ----------------
    def _style_chips(self):
        for source, b in self._chips.items():
            if b.isChecked():
                b.setStyleSheet(
                    "QPushButton { background:rgba(56,189,248,51);"
                    " color:#38BDF8; border:1px solid rgba(56,189,248,128);"
                    " border-radius:4px; padding:1px 8px; font-size:10px;"
                    " font-weight:600; }")
            else:
                b.setStyleSheet(
                    "QPushButton { background:#0A0A0C; color:#8E8E93;"
                    " border:1px solid rgba(255,255,255,26);"
                    " border-radius:4px; padding:1px 8px; font-size:10px; }"
                    "QPushButton:hover { color:#FFFFFF; }")

    def _select_app(self, source):
        if self._player is not None:
            try:
                self._player.stop()
            except RuntimeError:
                pass
        self._local_active = False
        self._style_chips()
        self.source_pill.setText(source)
        if not self._smtc_seen:
            title, artist, dur = MEDIA_DEMO.get(
                source, (source, "Lecteur Windows", "0:00"))
            self.title_lbl.setText(title)
            self.artist_lbl.setText(artist)
            self.duration_lbl.setText(dur)
            self._duration = self._parse_dur(dur)
            self._position = 0.0
            self._update_progress_ui()
            self._set_playing(True)
        RetroBeep.play(MEDIA_NOTES.get(source, [440])[0], 0.14,
                       self._volume / 100.0)

    @staticmethod
    def _parse_dur(text):
        try:
            mm, ss = str(text).split(":")
            return int(mm) * 60 + int(ss)
        except (ValueError, AttributeError):
            return 0.0

    # ---------------- fichier local (+ Audio) ----------------
    def _pick_local_audio(self):
        path, _f = QFileDialog.getOpenFileName(
            self, "Choisir un fichier audio ou vid\u00e9o", "",
            "Audio/Vid\u00e9o (*.mp3 *.wav *.ogg *.flac *.m4a *.mp4 *.avi "
            "*.mkv *.webm);;Tous les fichiers (*)")
        if not path:
            return
        name = os.path.basename(os.path.splitext(path)[0])
        self.title_lbl.setText(name)
        self.artist_lbl.setText("Fichier local \u00b7 {}"
                                .format(self.source_pill.text()))
        self._local_active = True
        self._set_playing(True)
        if not _HAS_QTMULTIMEDIA:
            self._position = 0.0
            self._duration = 0.0
            self._update_progress_ui()
            return
        if self._player is None:
            self._player = QMediaPlayer(self)
            self._audio_out = QAudioOutput(self)
            self._player.setAudioOutput(self._audio_out)
            self._audio_out.setVolume(self._volume / 100.0)
            self._player.positionChanged.connect(self._on_player_pos)
            self._player.durationChanged.connect(self._on_player_dur)
            self._player.mediaStatusChanged.connect(self._on_player_status)
        self._player.setSource(QUrl.fromLocalFile(path))
        self._player.play()

    def _on_player_pos(self, ms):
        self._position = ms / 1000.0
        self._update_progress_ui()

    def _on_player_dur(self, ms):
        if ms > 0:
            self._duration = ms / 1000.0
            self.duration_lbl.setText(self._fmt_time(self._duration))
            self._update_progress_ui()

    def _on_player_status(self, status):
        if _HAS_QTMULTIMEDIA and status == QMediaPlayer.EndOfMedia \
                and self._local_active:
            self._select_next()

    # ---------------- progression ----------------
    @staticmethod
    def _fmt_time(seconds):
        s = max(0, int(seconds))
        return "{}:{:02d}".format(s // 60, s % 60)

    def _update_progress_ui(self):
        if self._duration > 0:
            self.progress.set_ratio(self._position / self._duration)
        else:
            self.progress.set_ratio(0.0)
        self.current_lbl.setText(self._fmt_time(self._position))
        self.duration_lbl.setText(self._fmt_time(self._duration))

    def _on_seek(self, ratio):
        self._position = ratio * self._duration
        self._update_progress_ui()
        if self._local_active and self._player is not None:
            try:
                self._player.setPosition(int(ratio * self._duration * 1000))
            except RuntimeError:
                pass

    # ---------------- lecture / pause ----------------
    def _toggle_play(self):
        if self._local_active and self._player is not None:
            try:
                if self._playing:
                    self._player.pause()
                else:
                    self._player.play()
            except RuntimeError:
                pass
        self._set_playing(not self._playing)
        if not self._local_active:
            notes = MEDIA_NOTES.get(self.source_pill.text(), [440])
            freq = notes[0] if self._playing else 311.13
            RetroBeep.play(freq, 0.12, self._volume / 100.0)

    def _select_next(self):
        sources = [s for _d, s in MEDIA_APPS]
        idx = sources.index(self.source_pill.text()) \
            if self.source_pill.text() in sources else 0
        self._select_app(sources[(idx + 1) % len(sources)])

    def _set_playing(self, playing):
        self._playing = bool(playing)
        self._sync_play_pause_ui()

    def _sync_play_pause_ui(self):
        self.play_btn.setText("||  PAUSE" if self._playing
                              else "\u25b6  LECTURE")
        self.play_btn.setProperty("retroActive", bool(self._playing))
        self.play_btn.style().unpolish(self.play_btn)
        self.play_btn.style().polish(self.play_btn)
        self.status_badge.setText(
            "EN LECTURE" if self._playing else "EN PAUSE")
        self.status_badge.setObjectName(
            "MediaBadgeGreen" if self._playing else "MediaBadgeOrange")
        self.status_badge.style().unpolish(self.status_badge)
        self.status_badge.style().polish(self.status_badge)

    # ---------------- volume ----------------
    def _on_volume_moved(self, value):
        if self._suppress_volume:
            return
        self.volume_lbl.setText("{}%".format(value))
        if value == 0:
            self.vol_icon.setText("MUTE")
            self.vol_icon.setObjectName("VolIconMuted")
        else:
            self.vol_icon.setText("VOL")
            self.vol_icon.setObjectName("VolIcon")
        self.vol_icon.style().unpolish(self.vol_icon)
        self.vol_icon.style().polish(self.vol_icon)

    def _on_volume_applied(self):
        new = self.volume.value()
        delta = new - self._volume
        self._volume = new
        if delta > 0:
            self._media.volume_up(max(1, delta // 4))
        elif delta < 0:
            self._media.volume_down(max(1, abs(delta) // 4))
        if self._audio_out is not None:
            try:
                self._audio_out.setVolume(self._volume / 100.0)
            except RuntimeError:
                pass
        if new > 0:
            RetroBeep.play(440 + new * 3, 0.06, new / 100.0)

    # ---------------- SMTC reel ----------------
    def update_media(self, data):
        title = data.get("title")
        if title and not self._local_active:
            self._smtc_seen = True
            self.title_lbl.setText(str(title))
            self.title_lbl.setToolTip(str(title))
        artist = data.get("artist")
        if artist and not self._local_active:
            self.artist_lbl.setText(str(artist))
        playing = data.get("playing")
        if playing is not None and not self._local_active:
            self._set_playing(bool(playing))
        if data.get("smtc"):
            self.artist_lbl.setToolTip("Source : SMTC Windows")
        pos = data.get("position")
        dur = data.get("duration")
        if dur is not None and not self._local_active:
            self._duration = float(dur)
        if pos is not None and not self._local_active:
            self._position = float(pos)
        if not self._local_active:
            self._update_progress_ui()

    def current_title(self):
        return self.title_lbl.text()
# ============================================================
# ONGLET 4 : BUDGET & CONVERTISSEUR
# ============================================================
class CurveChart(QWidget):
    """Courbe du budget, copie du canvas de la maquette :
    - grille = 2 lignes horizontales rgba(255,255,255,0.06)
    - aire degradee 0.28 -> 0 (vert si dernier >= 0, sinon orange)
    - ligne 2.2px ; points 3.5 (normaux), 5 blanc (selection
      clic gauche), 6 bleu #38BDF8 (comparaison clic droit)
    - x : 14 -> w-28 ; y : marge 14 ; clic proche <= 26px."""

    point_left_clicked = Signal(int)
    point_right_clicked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._points = []
        self._selected = None
        self._compare = []
        self._coords = []
        self.setCursor(Qt.CrossCursor)

    def set_data(self, points, selected=None, compare=None):
        self._points = [float(x) for x in points]
        self._selected = selected
        self._compare = list(compare or [])
        self._compute_coords()
        self.update()

    def _compute_coords(self):
        w, h = self.width(), self.height()
        pts = self._points
        self._coords = []
        if w <= 0 or h <= 0 or not pts:
            return
        max_val = max(max(pts), 100.0)
        min_val = min(min(pts), 0.0)
        rng = (max_val - min_val) or 1.0
        for idx, val in enumerate(pts):
            if len(pts) == 1:
                x = w * 0.5
            else:
                x = 14 + (idx / (len(pts) - 1.0)) * (w - 28)
            y = h - 14 - ((val - min_val) / rng) * (h - 28)
            self._coords.append((x, y, val, idx))

    def _nearest(self, pos):
        mx, my = pos.x(), pos.y()
        best, best_dist = None, 26.0
        for x, y, val, idx in self._coords:
            d = ((x - mx) ** 2 + (y - my) ** 2) ** 0.5
            if d < best_dist:
                best_dist = d
                best = idx
        return best

    def mousePressEvent(self, event):
        idx = self._nearest(event.position())
        if idx is None:
            return
        if event.button() == Qt.LeftButton:
            self.point_left_clicked.emit(idx)
        elif event.button() == Qt.RightButton:
            self.point_right_clicked.emit(idx)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor(OLED))

        # grille : 2 lignes horizontales discretes
        p.setPen(QPen(QColor(255, 255, 255, 15), 1))
        for i in (1, 2):
            y = (h / 3.0) * i
            p.drawLine(0, int(y), w, int(y))

        pts = self._points
        if pts:
            is_positive = pts[-1] >= 0
            stroke = QColor(GREEN if is_positive else ORANGE)
        else:
            is_positive = True
            stroke = QColor(GREEN)

        self._compute_coords()
        coords = self._coords
        if len(coords) > 1:
            grad = QLinearGradient(0, 0, 0, h)
            top = QColor(56, 232, 176, 71) if is_positive \
                else QColor(255, 107, 43, 71)
            grad.setColorAt(0.0, top)
            grad.setColorAt(1.0, QColor(10, 10, 12, 0))
            area = QPainterPath()
            area.moveTo(coords[0][0], h)
            for x, y, _v, _i in coords:
                area.lineTo(x, y)
            area.lineTo(coords[-1][0], h)
            area.closeSubpath()
            p.fillPath(area, grad)

            line = QPainterPath()
            line.moveTo(coords[0][0], coords[0][1])
            for x, y, _v, _i in coords[1:]:
                line.lineTo(x, y)
            pen = QPen(stroke, 2.2)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawPath(line)

        for x, y, _v, idx in coords:
            if idx in self._compare:
                radius, fill = 6.0, QColor(BLUE)
            elif self._selected == idx:
                radius, fill = 5.0, QColor("#FFFFFF")
            else:
                radius, fill = 3.5, stroke
            p.setPen(Qt.NoPen)
            p.setBrush(fill)
            p.drawEllipse(QRectF(x - radius, y - radius, radius * 2,
                                 radius * 2))
        p.end()


class BudgetTab(QWidget):
    def __init__(self, budget, parent=None):
        super().__init__(parent)
        self._budget = budget
        self._currency = budget.currency
        if self._currency not in TO_AR:
            self._currency = "Ar"
        self._selected = None
        self._compare = []

        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)
        grid.setColumnStretch(0, 4)
        grid.setColumnStretch(1, 8)

        # ---------- carte gauche : saisie + devise ----------
        left, lay = _card((10, 9, 10, 9))
        row1 = QHBoxLayout()
        l1 = QLabel("+ Budget / Entr\u00e9e")
        l1.setStyleSheet(
            "font-size:10px; font-weight:600; color:{};".format(GREEN))
        h1 = QLabel("Entr\u00e9e \u21b5")
        h1.setObjectName("Tiny")
        row1.addWidget(l1)
        row1.addStretch(1)
        row1.addWidget(h1)
        lay.addLayout(row1)
        self.input_add = QLineEdit()
        self.input_add.setPlaceholderText("Montant + puis Entr\u00e9e")
        self.input_add.returnPressed.connect(lambda: self._submit("add"))
        lay.addWidget(self.input_add)

        row2 = QHBoxLayout()
        l2 = QLabel("- Prix / D\u00e9pense")
        l2.setStyleSheet(
            "font-size:10px; font-weight:600; color:{};".format(ORANGE))
        h2 = QLabel("Entr\u00e9e \u21b5")
        h2.setObjectName("Tiny")
        row2.addWidget(l2)
        row2.addStretch(1)
        row2.addWidget(h2)
        lay.addLayout(row2)
        self.input_sub = QLineEdit()
        self.input_sub.setPlaceholderText("Prix - puis Entr\u00e9e")
        self.input_sub.setProperty("expenseFocus", True)
        self.input_sub.returnPressed.connect(lambda: self._submit("sub"))
        lay.addWidget(self.input_sub)
        lay.addStretch(1)

        lay.addWidget(_hsep())
        bottom = QHBoxLayout()
        bottom.setSpacing(4)
        seg = QFrame()
        seg.setStyleSheet(
            "QFrame { background:#0A0A0C;"
            " border:1px solid rgba(255,255,255,26); border-radius:8px; }")
        seg_l = QHBoxLayout(seg)
        seg_l.setContentsMargins(2, 2, 2, 2)
        seg_l.setSpacing(2)
        self._curr_group = QButtonGroup(self)
        self._curr_buttons = {}
        for code, sym in CURRENCY_LABELS:
            b = QPushButton(sym)
            b.setObjectName("CurrBtn")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(16)
            self._curr_group.addButton(b)
            b.clicked.connect(lambda _=False, c=code: self.set_currency(c))
            self._curr_buttons[code] = b
            seg_l.addWidget(b)
        bottom.addWidget(seg)
        bottom.addStretch(1)
        reset = QPushButton("Reset")
        reset.setObjectName("LinkBtn")
        reset.setCursor(Qt.PointingHandCursor)
        reset.clicked.connect(self._reset)
        bottom.addWidget(reset)
        lay.addLayout(bottom)
        grid.addWidget(left, 0, 0)

        # ---------- carte droite : courbe interactive ----------
        right, rlay = _card((10, 9, 10, 9))
        head = QHBoxLayout()
        head.setSpacing(6)
        ct = QLabel("Courbe de suivi du budget")
        ct.setStyleSheet("font-size:11px; font-weight:600; color:#FFFFFF;")
        head.addWidget(ct)
        self.trend_badge = QLabel("\u2197 En hausse")
        self.trend_badge.setObjectName("BadgeGreen")
        head.addWidget(self.trend_badge)
        head.addStretch(1)
        self.info_lbl = QLabel("Clic G : point \u00b7 Clic D (x2) : comparer")
        self.info_lbl.setObjectName("MonoInfo")
        head.addWidget(self.info_lbl)
        rlay.addLayout(head)

        chart_box = QFrame()
        chart_box.setFixedHeight(126)
        chart_box.setStyleSheet(
            "QFrame { background:#0A0A0C;"
            " border:1px solid rgba(255,255,255,15); border-radius:12px; }")
        cb_lay = QVBoxLayout(chart_box)
        cb_lay.setContentsMargins(4, 4, 4, 4)
        self.chart = CurveChart()
        self.chart.point_left_clicked.connect(self._select_point)
        self.chart.point_right_clicked.connect(self._compare_point)
        cb_lay.addWidget(self.chart)
        rlay.addWidget(chart_box)

        foot = QHBoxLayout()
        s1 = QLabel("Solde actuel : ")
        s1.setObjectName("Muted")
        self.balance_lbl = QLabel("0 Ar")
        self.balance_lbl.setObjectName("MonoGreen")
        s2 = QLabel("D\u00e9pens\u00e9 : ")
        s2.setObjectName("Muted")
        self.spent_lbl = QLabel("0 Ar")
        self.spent_lbl.setObjectName("MonoOrange")
        foot.addWidget(s1)
        foot.addWidget(self.balance_lbl)
        foot.addStretch(1)
        foot.addWidget(s2)
        foot.addWidget(self.spent_lbl)
        rlay.addLayout(foot)
        grid.addWidget(right, 0, 1)

        self._curr_buttons[self._currency].setChecked(True)
        self._style_currency()
        self._budget.changed.connect(self.refresh)
        self.refresh()

    # ---------------- devise ----------------
    def _style_currency(self):
        for code, b in self._curr_buttons.items():
            if b.isChecked():
                b.setStyleSheet(
                    "QPushButton { background:rgba(56,189,248,51);"
                    " color:#38BDF8; border:none; border-radius:4px;"
                    " padding:0 6px; font-size:10px; font-weight:600;"
                    " font-family:'JetBrains Mono','Consolas',monospace; }")
            else:
                b.setStyleSheet(
                    "QPushButton { background:transparent; color:#8E8E93;"
                    " border:none; border-radius:4px; padding:0 6px;"
                    " font-size:10px;"
                    " font-family:'JetBrains Mono','Consolas',monospace; }"
                    "QPushButton:hover { color:#FFFFFF; }")

    def set_currency(self, code):
        self._currency = code
        self._style_currency()
        try:
            self._budget.set_currency(code)
        except Exception:
            pass
        self.refresh()

    # ---------------- saisie ----------------
    @staticmethod
    def _parse(text):
        try:
            return float(str(text).replace(",", "."))
        except ValueError:
            return None

    def _submit(self, mode):
        widget = self.input_add if mode == "add" else self.input_sub
        raw = self._parse(widget.text())
        if raw is None or raw <= 0:
            return
        amount_ar = raw * TO_AR[self._currency]
        if mode == "add":
            self._budget.add_income(amount_ar)
        else:
            self._budget.add_expense(amount_ar)
        widget.clear()

    def _reset(self):
        self._budget.reset_day()

    # ---------------- interactions courbe ----------------
    def _select_point(self, idx):
        self._selected = idx
        self._compare = []
        self.refresh()

    def _compare_point(self, idx):
        if len(self._compare) >= 2:
            self._compare = [idx]
            self.info_lbl.setText(
                "Point 1 s\u00e9lectionn\u00e9 (#{}) \u00b7 Clic droit sur un "
                "2e point".format(idx + 1))
        else:
            self._compare.append(idx)
            if len(self._compare) == 1:
                self.info_lbl.setText(
                    "Point 1 (#{}) \u00b7 Clic droit sur un 2e point"
                    .format(idx + 1))
        self.refresh()

    # ---------------- affichage ----------------
    def refresh(self):
        pts = self._budget.points()
        balance = self._budget.balance()
        spent = self._budget.spent()
        cur = self._currency

        self.balance_lbl.setText(format_money_ar(balance, cur))
        self.spent_lbl.setText(format_money_ar(spent, cur))

        last = pts[-1] if pts else 0.0
        prev = pts[-2] if len(pts) > 1 else 0.0
        if last >= prev:
            self.trend_badge.setText("\u2197 En hausse")
            self.trend_badge.setObjectName("BadgeGreen")
        else:
            self.trend_badge.setText("\u2198 En baisse")
            self.trend_badge.setObjectName("BadgeOrange")
        self.trend_badge.setStyleSheet("")

        if len(self._compare) == 2:
            i1, i2 = self._compare
            if i1 < len(pts) and i2 < len(pts):
                diff = pts[i2] - pts[i1]
                sign = "+" if diff >= 0 else ""
                label = "Augmentation" if diff >= 0 else "Diminution"
                self.info_lbl.setText("{} : {}{}".format(
                    label, sign, format_money_ar(diff, cur)))
        elif len(self._compare) == 1:
            self.info_lbl.setText(
                "Point 1 (#{}) \u00b7 Clic droit sur un 2e point"
                .format(self._compare[0] + 1))
        elif self._selected is not None and self._selected < len(pts):
            self.info_lbl.setText("Point #{} : {}".format(
                self._selected + 1, format_money_ar(pts[self._selected], cur)))

        self.chart.set_data(pts, self._selected, self._compare)

    def budget_summary(self):
        return "Solde actuel : {} (D\u00e9pens\u00e9 : {})".format(
            format_money_ar(self._budget.balance(), self._currency),
            format_money_ar(self._budget.spent(), self._currency))


# ============================================================
# ONGLET 5 : ETAGERE A FICHIERS
# ============================================================
class ShelfTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._files = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.drop_zone = QFrame()
        self.drop_zone.setObjectName("ShelfZone")
        self.drop_zone.setStyleSheet(
            "QFrame#ShelfZone { background:#141418;"
            " border:1px dashed rgba(255,255,255,38); border-radius:13px; }"
            "QFrame#ShelfZone:hover { border-color:#38BDF8; }")
        lay.addWidget(self.drop_zone)

        zlay = QVBoxLayout(self.drop_zone)
        zlay.setContentsMargins(12, 10, 12, 10)
        zlay.setSpacing(4)

        top = QHBoxLayout()
        t = QLabel("\u00c9tag\u00e8re \u00e0 fichiers")
        t.setStyleSheet("font-size:12px; font-weight:600; color:#FFFFFF;")
        top.addWidget(t)
        top.addStretch(1)
        add = QPushButton("+ Ajouter")
        add.setObjectName("AddBtn")
        add.setCursor(Qt.PointingHandCursor)
        add.clicked.connect(self._browse)
        top.addWidget(add)
        zlay.addLayout(top)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFixedHeight(118)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 2, 0, 2)
        self.grid.setSpacing(8)
        self.scroll.setWidget(self.grid_host)
        zlay.addWidget(self.scroll)

        foot = QHBoxLayout()
        hint = QLabel("Glissez-d\u00e9posez des fichiers ici")
        hint.setObjectName("Muted")
        top_lbl = hint
        foot.addWidget(hint)
        foot.addStretch(1)
        clear = QPushButton("Vider")
        clear.setObjectName("LinkBtn")
        clear.setCursor(Qt.PointingHandCursor)
        clear.clicked.connect(self._clear)
        foot.addWidget(clear)
        zlay.addLayout(foot)

        self.setAcceptDrops(True)
        self._render()

    # ---------------- drag & drop ----------------
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            self._add_path(url.toLocalFile())
        event.acceptProposedAction()

    # ---------------- gestion ----------------
    @staticmethod
    def _size_label(path):
        try:
            kb = max(1, round(os.path.getsize(path) / 1024.0))
        except OSError:
            kb = 1
        if kb >= 1024:
            return "{:.1f} Mo".format(kb / 1024.0)
        return "{} Ko".format(kb)

    def _add_path(self, path):
        if not path:
            return
        for f in self._files:
            if f["path"] == path:
                return
        self._files.insert(0, {"path": path,
                               "name": os.path.basename(path),
                               "size": self._size_label(path)})
        self._render()

    def _browse(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Choisir des fichiers")
        for f in files:
            self._add_path(f)

    def _remove(self, idx):
        if 0 <= idx < len(self._files):
            self._files.pop(idx)
            self._render()

    def _clear(self):
        self._files = []
        self._render()

    def _open(self, path):
        try:
            if sys.platform == "win32":
                os.startfile(path)  # noqa: S606
            else:
                subprocess.Popen(["xdg-open", path],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        except OSError:
            pass

    # ---------------- rendu grille 3 colonnes ----------------
    def _render(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        if not self._files:
            empty = QLabel("\u00c9tag\u00e8re vide")
            empty.setObjectName("Muted")
            empty.setAlignment(Qt.AlignCenter)
            self.grid.addWidget(empty, 0, 0, 1, 3)
            return
        for idx, f in enumerate(self._files[:24]):
            row = QFrame()
            row.setStyleSheet(
                "QFrame { background:#0A0A0C;"
                " border:1px solid rgba(255,255,255,26); border-radius:8px; }")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(6, 4, 2, 4)
            rl.setSpacing(6)
            icon = QLabel("\U0001F4C4")
            icon.setStyleSheet("font-size:13px; border:none;")
            rl.addWidget(icon)
            col = QVBoxLayout()
            col.setSpacing(0)
            name = QLabel(f["name"])
            name.setStyleSheet(
                "font-size:10px; font-weight:500; color:#FFFFFF; border:none;")
            name.setToolTip(f["name"])
            size = QLabel(f["size"])
            size.setStyleSheet(
                "font-size:9px; color:#8E8E93; border:none;")
            col.addWidget(name)
            col.addWidget(size)
            rl.addLayout(col, 1)
            rm = QPushButton("\u00d7")
            rm.setFixedSize(16, 16)
            rm.setCursor(Qt.PointingHandCursor)
            rm.setStyleSheet(
                "QPushButton { background:transparent; color:#8E8E93;"
                " border:none; font-size:11px; }"
                "QPushButton:hover { color:#FF6B6B; }")
            rm.clicked.connect(lambda _=False, i=idx: self._remove(i))
            rl.addWidget(rm)
            row.mousePressEvent = (lambda event, p=f["path"]:
                                   self._open(p))
            r, c = divmod(idx, 3)
            self.grid.addWidget(row, r, c)
        for c in range(3):
            self.grid.setColumnStretch(c, 1)


# ============================================================
# ONGLET 6 : ASSISTANT VOCAL & TEXTE NOVA
# ============================================================
class VoiceTab(QWidget):
    listening_changed = Signal(bool)

    def __init__(self, budget_tab, media_tab, home_tab, parent=None):
        super().__init__(parent)
        self._budget_tab = budget_tab
        self._media_tab = media_tab
        self._home_tab = home_tab
        self._mic_active = True
        self._voice = None
        self.chloe = ChloeBrain()
        self._chloe_mode = "dm"
        self._chloe_worker = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        card, cl = _card((12, 10, 12, 10))
        lay.addWidget(card)

        # --- ligne 1 : statut + micro ---
        top = QHBoxLayout()
        top.setSpacing(8)
        self.dot = QLabel("\u25cf")
        self.dot.setStyleSheet("color:#38BDF8; font-size:10px;")
        top.addWidget(self.dot)
        vt = QLabel("NOVA Vocal & Texte")
        vt.setStyleSheet("font-size:12px; font-weight:500; color:#FFFFFF;")
        top.addWidget(vt)
        top.addStretch(1)
        self.mic_btn = QPushButton("Micro Actif")
        self.mic_btn.setObjectName("MicBtn")
        self.mic_btn.setCursor(Qt.PointingHandCursor)
        self.mic_btn.clicked.connect(self._toggle_mic)
        top.addWidget(self.mic_btn)
        cl.addLayout(top)

        # --- ligne 1bis : Chloé — modes DM / Scénario ---
        chloe_row = QHBoxLayout()
        chloe_row.setSpacing(6)
        self.chloe_lbl = QLabel("Chloé :")
        self.chloe_lbl.setObjectName("Muted")
        chloe_row.addWidget(self.chloe_lbl)
        self.chloe_status = QLabel("hors ligne")
        self.chloe_status.setObjectName("Tiny")
        chloe_row.addWidget(self.chloe_status)
        chloe_row.addStretch(1)
        self._mode_group = QButtonGroup(self)
        self.mode_dm_btn = QPushButton("DM")
        self.mode_scen_btn = QPushButton("SC\u00c9NARIO")
        for b in (self.mode_dm_btn, self.mode_scen_btn):
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(18)
            self._mode_group.addButton(b)
        self.mode_dm_btn.setChecked(True)
        self.mode_dm_btn.clicked.connect(lambda: self._set_mode("dm"))
        self.mode_scen_btn.clicked.connect(
            lambda: self._set_mode("scenario"))
        self._style_mode_buttons()
        chloe_row.addWidget(self.mode_dm_btn)
        chloe_row.addWidget(self.mode_scen_btn)
        cl.addLayout(chloe_row)
        self._refresh_chloe_status()

        # --- ligne 2 : onde sonore ---
        wave_box = QFrame()
        wave_box.setFixedHeight(44)
        wave_box.setStyleSheet(
            "QFrame { background:#0A0A0C;"
            " border:1px solid rgba(255,255,255,15); border-radius:8px; }")
        wb_lay = QVBoxLayout(wave_box)
        wb_lay.setContentsMargins(8, 2, 8, 2)
        self.wave = WaveWidget()
        self.wave.set_rest_style(mic_active=True)
        self.wave.mouseReleaseEvent = (lambda event:
                                       self._start_dictation())
        self.wave.setToolTip("Cliquer l'onde pour parler \u00e0 NOVA")
        wb_lay.addWidget(self.wave)
        cl.addWidget(wave_box)

        # --- ligne 3 : reponse + tag ---
        reply_row = QFrame()
        reply_row.setStyleSheet(
            "QFrame { background:#0A0A0C;"
            " border:1px solid rgba(255,255,255,15); border-radius:8px; }")
        rr_lay = QHBoxLayout(reply_row)
        rr_lay.setContentsMargins(10, 5, 10, 5)
        rr_lay.setSpacing(8)
        self.reply_lbl = QLabel("Pr\u00eat. \u00c9crivez ou parlez \u00e0 NOVA.")
        self.reply_lbl.setStyleSheet(
            "font-size:11px; color:rgba(255,255,255,230); border:none;")
        rr_lay.addWidget(self.reply_lbl, 1)
        self.tag_lbl = QLabel("NOVA")
        self.tag_lbl.setObjectName("MonoGreen")
        rr_lay.addWidget(self.tag_lbl)
        cl.addWidget(reply_row)

        # --- ligne 4 : saisie texte ---
        self.input = QLineEdit()
        self.input.setPlaceholderText(
            "\u00c9crire une commande ou question \u00e0 NOVA puis Entr\u00e9e...")
        self.input.returnPressed.connect(self._submit)
        cl.addWidget(self.input)
        cl.addStretch(1)

    # ---------------- Chloé ----------------
    def _set_mode(self, mode):
        self._chloe_mode = mode
        self._style_mode_buttons()

    def _style_mode_buttons(self):
        for b, mode in ((self.mode_dm_btn, "dm"),
                        (self.mode_scen_btn, "scenario")):
            if b.isChecked() and self._chloe_mode == mode:
                b.setStyleSheet(
                    "QPushButton { background:rgba(56,189,248,51);"
                    " color:#38BDF8; border:1px solid"
                    " rgba(56,189,248,128); border-radius:4px;"
                    " padding:0 8px; font-size:10px; font-weight:600; }")
            else:
                b.setStyleSheet(
                    "QPushButton { background:#0A0A0C; color:#8E8E93;"
                    " border:1px solid rgba(255,255,255,26);"
                    " border-radius:4px; padding:0 8px; font-size:10px; }"
                    "QPushButton:hover { color:#FFFFFF; }")

    def _refresh_chloe_status(self):
        if self.chloe.disponible:
            self.chloe_status.setText("prête (Ollama local)")
            self.chloe_status.setStyleSheet("color:#38E8B0; font-size:10px;")
        else:
            self.chloe_status.setText(
                "hors ligne — lance importer_chloe.py + Ollama")
            self.chloe_status.setStyleSheet(
                "color:#8E8E93; font-size:10px;")

    def _ask_chloe(self, text):
        mode = self._chloe_mode if self.chloe.scenario_disponible else "dm"
        if not self.chloe.disponible:
            self._reponse_locale(text)
            return
        tag = "PENNY" if mode == "scenario" else "CHLO\u00c9"
        self.tag_lbl.setText(tag)
        self.tag_lbl.setObjectName(
            "MonoOrange" if mode == "scenario" else "MonoGreen")
        self.tag_lbl.style().unpolish(self.tag_lbl)
        self.tag_lbl.style().polish(self.tag_lbl)
        self.reply_lbl.setText("Chloé réfléchit...")
        self._chloe_worker = ChloeWorker(self.chloe, text, mode, self)
        self._chloe_worker.replied.connect(self._on_chloe_reply)
        self._chloe_worker.failed.connect(self._on_chloe_fail)
        self._chloe_worker.finished.connect(self._on_chloe_done)
        self._chloe_worker.start()

    def _on_chloe_reply(self, tag, texte):
        self.tag_lbl.setText(tag)
        self.reply_lbl.setText(texte)
        self.reply_lbl.setToolTip(texte)

    def _on_chloe_fail(self, message):
        self.tag_lbl.setText("NOVA")
        self.reply_lbl.setText(
            "Chloé hors ligne ({}). Commandes locales actives.".format(
                message[:80]))

    def _on_chloe_done(self):
        if self._chloe_worker is not None:
            self._chloe_worker.deleteLater()
            self._chloe_worker = None

    def _reponse_locale(self, text):
        self.tag_lbl.setText("NOVA")
        self.reply_lbl.setText(
            "Exécuté pour « {} » — prêt pour la suite.".format(text))

    # ---------------- micro ----------------
    def _toggle_mic(self):
        self._mic_active = not self._mic_active
        self._apply_mic_style()
        self.wave.set_rest_style(mic_active=self._mic_active)
        self.listening_changed.emit(self._mic_active)

    def _apply_mic_style(self):
        if self._mic_active:
            self.mic_btn.setText("Micro Actif")
            self.mic_btn.setStyleSheet(
                "QPushButton { background:#38BDF8; color:#05101A;"
                " border:none; border-radius:9px; padding:1px 10px;"
                " font-size:11px; font-weight:600; }")
            self.dot.setStyleSheet("color:#38BDF8; font-size:10px;")
        else:
            self.mic_btn.setText("Micro Coup\u00e9")
            self.mic_btn.setStyleSheet(
                "QPushButton { background:rgba(255,255,255,26);"
                " color:#FFFFFF; border:none; border-radius:9px;"
                " padding:1px 10px; font-size:11px; font-weight:600; }")
            self.dot.setStyleSheet("color:#8E8E93; font-size:10px;")

    def set_active(self, on):
        pass

    def set_level(self, level):
        self.wave.set_level(level if self._mic_active else 0.0)

    # ---------------- dictée ----------------
    def _start_dictation(self):
        if not self._mic_active or self._voice is not None:
            return
        self.reply_lbl.setText("J'\u00e9coute...")
        self.tag_lbl.setText("NOVA")
        self._voice = VoiceWorker(self)
        self._voice.transcript.connect(self._on_transcript)
        self._voice.failed.connect(self._on_voice_fail)
        self._voice.finished.connect(self._on_voice_done)
        self._voice.start()

    def _on_transcript(self, text):
        self._process(text)

    def _on_voice_fail(self, message):
        self.reply_lbl.setText(message)
        self.tag_lbl.setText("NOVA")

    def _on_voice_done(self):
        if self._voice is not None:
            self._voice.deleteLater()
            self._voice = None

    # ---------------- saisie texte ----------------
    def _submit(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self._process(text)

    # ---------------- routeur de commandes (maquette) ----------------
    def _process(self, text):
        t = (text or "").lower().strip()
        if not t:
            return
        if ("budget" in t or "solde" in t or "argent" in t):
            self.tag_lbl.setText("BUDGET")
            self.reply_lbl.setText(self._budget_tab.budget_summary())
        elif ("pause" in t or "lecture" in t or "musique" in t):
            self._media_tab._media.toggle_play()
            self.tag_lbl.setText("M\u00c9DIA")
            state = "Lecture relanc\u00e9e" if not self._media_tab._playing \
                else "Mis en pause"
            self.reply_lbl.setText("{} : {}".format(
                self._media_tab.source_pill.text(), state))
        elif "suivant" in t:
            self._media_tab._media.next_track()
            self.tag_lbl.setText("M\u00c9DIA")
            self.reply_lbl.setText("Piste suivante : {}".format(
                self._media_tab.current_title()))
        elif ("pr\u00e9c\u00e9dent" in t or "precedent" in t):
            self._media_tab._media.prev_track()
            self.tag_lbl.setText("M\u00c9DIA")
            self.reply_lbl.setText("Piste pr\u00e9c\u00e9dente : {}".format(
                self._media_tab.current_title()))
        elif ("cpu" in t or "ram" in t or "pc" in t):
            self.tag_lbl.setText("SYST\u00c8ME")
            self.reply_lbl.setText(
                "RAM utilis\u00e9e : {} \u00b7 Mode Jeu actif".format(
                    self._system_ram()))
        elif ("m\u00e9t\u00e9o" in t or "meteo" in t):
            self.tag_lbl.setText("M\u00c9T\u00c9O")
            self.reply_lbl.setText(self._home_tab.weather_summary())
        else:
            self._ask_chloe(text)

    @staticmethod
    def _system_ram():
        try:
            import psutil
            vm = psutil.virtual_memory()
            return "{:.1f} / {:.1f} Go".format(
                vm.used / (1024 ** 3), vm.total / (1024 ** 3))
        except Exception:
            return "n/d"


# ============================================================
# CONTENEUR PRINCIPAL (header + onglets + dock)
# ============================================================
class Drawer(QWidget):
    pin_changed = Signal(bool)
    listening_changed = Signal(bool)
    city_requested = Signal(str)
    closed = Signal()

    def __init__(self, budget, media, parent=None):
        super().__init__(parent)
        self.setFixedSize(560, 288)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        # ---------- header ----------
        header = QHBoxLayout()
        header.setSpacing(6)
        header.addWidget(NovaLogo())
        self.title_lbl = QLabel(TABS[0][1])
        self.title_lbl.setObjectName("HeaderTitle")
        header.addWidget(self.title_lbl)
        sep = QLabel("|")
        sep.setStyleSheet("color:rgba(255,255,255,64); font-size:11px;")
        header.addWidget(sep)
        self.sub_lbl = QLabel(TABS[0][2])
        self.sub_lbl.setObjectName("HeaderSub")
        header.addWidget(self.sub_lbl)
        header.addStretch(1)

        self.battery_lbl = QLabel("--%")
        self.battery_lbl.setObjectName("BatteryVal")
        header.addWidget(self.battery_lbl)
        self.battery_icon = BatteryIcon()
        header.addWidget(self.battery_icon)
        sep2 = QLabel("|")
        sep2.setStyleSheet("color:rgba(255,255,255,38); font-size:11px;")
        header.addWidget(sep2)
        self.pin_btn = HeaderBtn("pin")
        self.pin_btn.setToolTip("\u00c9pingler l'encoche")
        self.pin_btn.toggled.connect(self.pin_changed)
        header.addWidget(self.pin_btn)
        close_btn = HeaderBtn("close")
        close_btn.setToolTip("R\u00e9duire en point noir (Ctrl+Espace)")
        close_btn.clicked.connect(self.closed)
        header.addWidget(close_btn)
        root.addLayout(header)
        root.addWidget(_hsep())

        # ---------- onglets ----------
        self.stack = QStackedWidget()
        self.home_tab = HomeTab()
        self.perf_tab = PerfTab()
        self.media_tab = MediaTab(media)
        self.budget_tab = BudgetTab(budget)
        self.shelf_tab = ShelfTab()
        self.voice_tab = VoiceTab(self.budget_tab, self.media_tab,
                                  self.home_tab)
        for tab in (self.home_tab, self.perf_tab, self.media_tab,
                    self.budget_tab, self.shelf_tab, self.voice_tab):
            self.stack.addWidget(tab)
        root.addWidget(self.stack, 1)

        # ---------- dock ----------
        dock_row = QHBoxLayout()
        dock_row.addStretch(1)
        dock = QFrame()
        dock.setObjectName("DockPill")
        dock.setFixedHeight(34)
        dl = QHBoxLayout(dock)
        dl.setContentsMargins(10, 2, 10, 2)
        dl.setSpacing(12)
        self.dock_buttons = []
        for i, (key, title, sub) in enumerate(TABS):
            b = DockButton(key, "{} - {}".format(title, sub))
            b.clicked.connect(lambda _=False, idx=i: self._select_tab(idx))
            self.dock_buttons.append(b)
            dl.addWidget(b)
        dock_row.addWidget(dock)
        dock_row.addStretch(1)
        root.addLayout(dock_row)

        self._select_tab(0)
        self.home_tab.city_requested.connect(self.city_requested)
        self.voice_tab.listening_changed.connect(self.listening_changed)

    # ---------------- navigation ----------------
    def _select_tab(self, index):
        self.stack.setCurrentIndex(index)
        _key, title, sub = TABS[index]
        self.title_lbl.setText(title)
        self.sub_lbl.setText(sub)
        for i, b in enumerate(self.dock_buttons):
            b.set_active(i == index)

    # ---------------- batterie ----------------
    def set_battery(self, data):
        pct = data.get("battery")
        plugged = bool(data.get("plugged"))
        if pct is None:
            self.battery_lbl.setText("--%")
        else:
            self.battery_lbl.setText("{:.0f}%".format(pct))
        self.battery_icon.set_battery(pct, plugged)
