# ============================================================
# NOVA HUD - drawer.py
# Tiroir deploye 560x288 COLLE au bord haut, copie exacte de
# la maquette "Desktop Island" (v4) :
# - Header : badge 2 points bleus | titre | sous-titre ;
#   batterie + epingle + fermer (pas de micro dans le header)
# - Home : HEURE LOCALE (clock mono 24px, ACTIF) + horloge
#   FRANCE (PARIS) mono bleu 14px + METEO (TNR/PAR/TYO, temp
#   orange, min/max, humidite)
# - Systeme : header "SYSTEM" + Zero Lag ORANGE, 3 anneaux
#   circulaires 48px CPU/RAM/DISK (remplissage conique orange
#   #FF6B2B, centre #141418, % mono), footer "Memoire vive"
#   + Go ; Mode Jeu + bouton "Liberer RAM" (boost_ram reel)
# - Budget : saisie + entree, devise Ar/$/e (base Ariary),
#   courbe interactive : clic gauche = point, clic droit x2
#   = comparaison ; tendance >= -> En hausse
# - Etagere : grille 3 colonnes, drag & drop, Vider,
#   + raccourci "Lancer Ollama" (serveur + modele verifie)
# - NOVA : interface epuree (boutons DM / Scénario, bulles,
#   saisie) ; reponse ecrite + voix TTS (pyttsx3) en meme
#   temps, commandes PC locales (budget, media, systeme,
#   meteo) routees avant Chloé, repli hors ligne
# - Dock : pilule #121216, boutons ronds 30px, active blanc
# ============================================================
import os
import shutil
import subprocess
import sys

from PySide6.QtCore import QThread, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter,
                           QPainterPath, QPen)
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFileDialog,
                               QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton,
                               QScrollArea, QStackedWidget,
                               QVBoxLayout, QWidget)

from nova.chloe import (ChloeBrain, ChloeWorker, TtsWorker, WarmupWorker,
                        importer_depuis_bot)
from nova.eyes_widget import NovaLogo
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
    ("budget", "Budget",   "Courbe & Convertisseur"),
    ("shelf",  "\u00c9tag\u00e8re", "D\u00e9p\u00f4t rapide de fichiers"),
    ("voice",  "NOVA",     "Chlo\u00e9 & Penny"),
]

# Taux de conversion, base Ariary (maquette : 4650 Ar = 1 $)
RATES_FROM_AR = {"Ar": 1.0, "USD": 1.0 / 4650.0, "EUR": 1.0 / 5050.0}
TO_AR = {"Ar": 1.0, "USD": 4650.0, "EUR": 5050.0}

# Variables passees a 'ollama serve' quand NOVA le lance lui-meme :
# flash attention + cache KV quantifie = reponses plus rapides et
# moins de RAM (gratuit, applique automatiquement).
OLLAMA_ENV = {"OLLAMA_FLASH_ATTENTION": "1", "OLLAMA_KV_CACHE_TYPE": "q8_0"}


def _dossier_modeles(config=None):
    """Dossier des modeles sur un disque avec de la place.
    Priorite : cle "ollama_models" de chloe.json, sinon un dossier
    de la forme 'X:' + 'OllamaModels' existant (E:, D:...). None
    sinon -> Ollama garde son dossier par defaut sur C:."""
    if config:
        chemin = str(config.get("ollama_models") or "").strip()
        if chemin and os.path.isdir(chemin):
            return chemin
    for lettre in "DEFGHIJKLMNOPQRSTUVWXYZ":
        candidat = "{}:\\OllamaModels".format(lettre)
        if os.path.isdir(candidat):
            return candidat
    return None


def _env_ollama(config=None):
    """Environnement pour ollama serve / pull : reglages de vitesse
    + dossier de modeles sur le disque qui a de la place."""
    env = dict(os.environ)
    env.update(OLLAMA_ENV)
    dossier = _dossier_modeles(config)
    if dossier:
        env["OLLAMA_MODELS"] = dossier
    return env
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
        fr_head = QHBoxLayout()
        fr_lbl = QLabel("FRANCE (PARIS)")
        fr_lbl.setObjectName("CardLabel")
        fr_head.addWidget(fr_lbl)
        fr_head.addStretch(1)
        self.fr_zone_lbl = QLabel("")
        self.fr_zone_lbl.setObjectName("Tiny")
        fr_head.addWidget(self.fr_zone_lbl)
        lay.addLayout(fr_head)
        self.clock_fr = QLabel("--:--:--")
        self.clock_fr.setObjectName("MonoFr")
        lay.addWidget(self.clock_fr)

        lay.addWidget(_hsep())
        foot = QHBoxLayout()
        f1 = QLabel("Repli auto souris : 0,1s")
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

    # ---------------- horloges (locale + France) ----------------
    def _heure_france(self):
        import datetime
        try:
            from zoneinfo import ZoneInfo
            return datetime.datetime.now(ZoneInfo("Europe/Paris")), ""
        except Exception:
            # sans tzdata : UTC+1 fixe (heure d'hiver), signale honnetement
            utc = datetime.datetime.now(datetime.timezone.utc)
            return (utc + datetime.timedelta(hours=1),
                    "UTC+1 fixe (tzdata absent)")

    def _tick(self):
        import datetime
        now = datetime.datetime.now()
        self.clock.setText(now.strftime("%H:%M:%S"))
        wd = WEEKDAYS_FR[now.weekday()]
        mo = MONTHS_FR[now.month - 1]
        self.date_lbl.setText(
            "{}, {} {} {}".format(wd, now.day, mo, now.year))
        now_fr, note = self._heure_france()
        self.clock_fr.setText(now_fr.strftime("%H:%M:%S"))
        self.fr_zone_lbl.setText(note)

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
class OllamaCheckWorker(QThread):
    """Verifie en fond que le serveur Ollama tourne et que le
    modele de Chloé / Penny est bien présent (GET /api/tags)."""
    checked = Signal(bool, str, bool)   # (en marche, message, modele pret)

    def __init__(self, brain, parent=None):
        super().__init__(parent)
        self._brain = brain
        self.corrected = False

    def run(self):
        from nova.chloe import requests, GROQ_MODELS_URL
        if (str(self._brain.config.get("moteur") or "")
                .strip().lower() == "groq"):
            self._verifier_groq(requests, GROQ_MODELS_URL)
            return
        host = str(self._brain.config.get("host") or "").rstrip("/")
        modele = str(self._brain.config.get("model") or "")
        if not requests or not host:
            self.checked.emit(False, "", False)
            return
        try:
            r = requests.get(host + "/api/tags", timeout=2)
            noms = [str(m.get("name") or "")
                    for m in (r.json().get("models") or [])]
        except Exception:
            self.checked.emit(False, "", False)
            return
        # Detection GPU NVIDIA (accelleration : reponses en 1-3 s)
        self.gpu = ""
        try:
            exe = shutil.which("nvidia-smi")
            if exe:
                p = subprocess.run([exe, "-L"], capture_output=True,
                                   text=True, timeout=3)
                if p.returncode == 0 and p.stdout.strip():
                    self.gpu = p.stdout.strip().splitlines()[0].strip()
        except Exception:
            self.gpu = ""
        if not modele:
            self.checked.emit(True,
                              "en marche \u00b7 configure le mod\u00e8le "
                              "(Importer BOT.py)", False)
            return
        avant = str(self._brain.config.get("model") or "")
        pret = self._brain.resoudre_modele(noms)
        apres = str(self._brain.config.get("model") or "")
        self.corrected = bool(pret and apres.lower() != avant.lower())
        gpu_txt = ""
        if getattr(self, "gpu", ""):
            gpu_txt = " \u00b7 GPU: " + self.gpu.split("(")[0].strip()[:28]
        if pret:
            msg = "en marche \u00b7 mod\u00e8le pr\u00eat"
            if self.corrected:
                msg = ("en marche \u00b7 mod\u00e8le r\u00e9par\u00e9 (" +
                       apres[:40] + ")")
            self.checked.emit(True, msg + gpu_txt, True)
        else:
            noms_vus = [n for n in noms if n]
            if not noms_vus:
                msg = ("en marche \u00b7 AUCUN mod\u00e8le install\u00e9 "
                       "(ollama list / OLLAMA_MODELS)")
            else:
                msg = ("en marche \u00b7 mod\u00e8le ABSENT (install\u00e9s : " +
                       ", ".join(n[:28] for n in noms_vus[:3]) + ")")
            self.checked.emit(True, msg, False)


    def _verifier_groq(self, requests, url):
        """Statut du moteur Groq : cle presente ? acceptee ?"""
        cle = str(self._brain.config.get("groq_api_key")
                  or "").strip()
        if not cle:
            self.checked.emit(
                False, "Groq : colle ta cl\u00e9 API gratuite "
                       "(console.groq.com/keys)", False)
            return
        try:
            r = requests.get(url, timeout=4,
                             headers={"Authorization":
                                      "Bearer " + cle})
            statut = r.status_code
        except Exception:
            self.checked.emit(False,
                              "Groq injoignable (internet ?)",
                              False)
            return
        if statut == 200:
            self.checked.emit(True,
                              "Groq connect\u00e9 (cloud, r\u00e9ponse "
                              "rapide)", True)
        elif statut == 401:
            self.checked.emit(False,
                              "Groq : cl\u00e9 refus\u00e9e (401) - "
                              "recolle-la", False)
        else:
            self.checked.emit(
                False, "Groq : erreur {}".format(statut), False)


class ShelfTab(QWidget):
    chloe_config_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._files = []
        self._selected = []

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
        hint = QLabel("Clic = s\u00e9lectionner \u00b7 double-clic = ouvrir")
        hint.setObjectName("Muted")
        foot.addWidget(hint)
        foot.addStretch(1)
        self.open_sel_btn = QPushButton("Ouvrir")
        self.open_sel_btn.setObjectName("LinkBtn")
        self.open_sel_btn.setCursor(Qt.PointingHandCursor)
        self.open_sel_btn.clicked.connect(self._open_selected)
        foot.addWidget(self.open_sel_btn)
        self.del_sel_btn = QPushButton("Supprimer la s\u00e9lection")
        self.del_sel_btn.setObjectName("LinkBtn")
        self.del_sel_btn.setCursor(Qt.PointingHandCursor)
        self.del_sel_btn.clicked.connect(self._remove_selected)
        foot.addWidget(self.del_sel_btn)
        zlay.addLayout(foot)

        zlay.addWidget(_hsep())
        ollama_row = QHBoxLayout()
        ollama_row.setSpacing(6)
        ol = QLabel("MOTEUR IA (Chlo\u00e9 & Penny)")
        ol.setObjectName("CardLabel")
        ollama_row.addWidget(ol)
        self.ollama_status = QLabel("v\u00e9rification...")
        self.ollama_status.setObjectName("Tiny")
        ollama_row.addWidget(self.ollama_status)
        ollama_row.addStretch(1)
        self.ollama_btn = QPushButton("Lancer Ollama")
        self.ollama_btn.setObjectName("RoundBtn")
        self.ollama_btn.setCursor(Qt.PointingHandCursor)
        self.ollama_btn.setToolTip(
            "D\u00e9marre le serveur Ollama (n\u00e9cessaire pour Chlo\u00e9 et "
            "Penny), puis v\u00e9rifie que ton mod\u00e8le est bien l\u00e0")
        self.ollama_btn.clicked.connect(self._ollama_lancer)
        ollama_row.addWidget(self.ollama_btn)
        zlay.addLayout(ollama_row)

        chloe_row = QHBoxLayout()
        chloe_row.setSpacing(6)
        self.chloe_state_lbl = QLabel("Chlo\u00e9 : v\u00e9rification...")
        self.chloe_state_lbl.setObjectName("Tiny")
        chloe_row.addWidget(self.chloe_state_lbl)
        chloe_row.addStretch(1)
        self.btn_import = QPushButton("Importer BOT.py...")
        self.btn_import.setObjectName("RoundBtn")
        self.btn_import.setCursor(Qt.PointingHandCursor)
        self.btn_import.setToolTip(
            "Choisis ton fichier BOT.py : les personas de Chlo\u00e9 (DM) et "
            "Penny (Sc\u00e9nario) sont import\u00e9s automatiquement")
        self.btn_import.clicked.connect(self._importer_bot)
        chloe_row.addWidget(self.btn_import)
        self.btn_pull = QPushButton("T\u00e9l\u00e9charger le mod\u00e8le")
        self.btn_pull.setObjectName("RoundBtn")
        self.btn_pull.setCursor(Qt.PointingHandCursor)
        self.btn_pull.setToolTip(
            "Lance 'ollama pull' pour t\u00e9l\u00e9charger le mod\u00e8le de "
            "Chlo\u00e9 / Penny (plusieurs minutes, sans fen\u00eatre noire)")
        self.btn_pull.clicked.connect(self._pull_modele)
        chloe_row.addWidget(self.btn_pull)
        zlay.addLayout(chloe_row)

        moteur_row = QHBoxLayout()
        moteur_row.setSpacing(6)
        self.moteur_combo = QComboBox()
        self.moteur_combo.addItem("Ollama local", "ollama")
        self.moteur_combo.addItem(
            "Groq cloud (gratuit, rapide)", "groq")
        self.moteur_combo.setToolTip(
            "Groq = cloud GRATUIT tr\u00e8s rapide (cl\u00e9 API sur "
            "console.groq.com/keys). Si Groq est indisponible, "
            "NOVA retombe toute seule sur Ollama local.")
        moteur_row.addWidget(self.moteur_combo)
        self.groq_key_edit = QLineEdit()
        self.groq_key_edit.setEchoMode(QLineEdit.Password)
        self.groq_key_edit.setPlaceholderText(
            "cl\u00e9 API Groq (gsk_...)")
        self.groq_key_edit.setToolTip(
            "Colle ici ta cl\u00e9 API gratuite cr\u00e9\u00e9e sur "
            "console.groq.com/keys, puis choisis Groq ci-dessus")
        moteur_row.addWidget(self.groq_key_edit, 1)
        zlay.addLayout(moteur_row)

        self._ollama_worker = None
        self._warm_worker = None
        self._warm_lance = False
        self._pull_timer = QTimer(self)
        self._pull_timer.setInterval(8000)
        self._pull_timer.timeout.connect(self._ollama_verifier)
        self._brain = ChloeBrain()
        self._moteur_charger()
        self.moteur_combo.currentIndexChanged.connect(
            self._moteur_change)
        self.groq_key_edit.editingFinished.connect(
            self._moteur_sauver)
        QTimer.singleShot(800, self._ollama_verifier)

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

    # ---------------- selection de fichiers ----------------
    def _toggle_select(self, path):
        if path in self._selected:
            self._selected.remove(path)
        else:
            self._selected.append(path)
        self._render()

    def _open_selected(self):
        for p in list(self._selected):
            self._open(p)

    def _remove_selected(self):
        if not self._selected:
            return
        self._files = [f for f in self._files
                       if f["path"] not in self._selected]
        self._selected = []
        self._render()

    # ---------------- raccourci Ollama ----------------
    def _ollama_verifier(self):
        if self._ollama_worker is not None:
            return
        self._ollama_worker = OllamaCheckWorker(ChloeBrain(), self)
        self._ollama_worker.checked.connect(self._on_ollama_checked)
        self._ollama_worker.finished.connect(self._on_ollama_done)
        self._ollama_worker.start()

    # ---------------- moteur IA (Ollama / Groq) ----------------
    def _moteur_charger(self):
        moteur = (str(self._brain.config.get("moteur") or "")
                  .strip().lower())
        if moteur not in ("groq", "ollama"):
            moteur = self._brain._moteur_config()
        self.moteur_combo.blockSignals(True)
        self.moteur_combo.setCurrentIndex(
            1 if moteur == "groq" else 0)
        self.moteur_combo.blockSignals(False)
        self.groq_key_edit.setText(
            str(self._brain.config.get("groq_api_key") or ""))
        self._moteur_ui()

    def _moteur_ui(self):
        """En mode Groq : rien a installer ni lancer localement,
        les boutons Ollama sont masques."""
        groq = self._brain._moteur_config() == "groq"
        self.ollama_btn.setVisible(not groq)
        self.btn_pull.setVisible(not groq)

    def _moteur_change(self, idx):
        self._brain.config["moteur"] = (
            "groq" if self.moteur_combo.itemData(idx) == "groq"
            else "ollama")
        self._moteur_ui()
        self._moteur_sauver()

    def _moteur_sauver(self):
        self._brain.config["groq_api_key"] = \
            self.groq_key_edit.text().strip()
        self._brain._sauver_config()
        self.chloe_config_changed.emit()
        self._refresh_chloe_state()
        self._ollama_verifier()

    def _refresh_chloe_state(self):
        if self._brain.disponible:
            if self._brain._moteur() == "groq":
                self.chloe_state_lbl.setText(
                    "Chlo\u00e9 : pr\u00eate (Groq cloud)")
            else:
                self.chloe_state_lbl.setText(
                    "Chlo\u00e9 : pr\u00eate")
            self.chloe_state_lbl.setStyleSheet(
                "color:#38E8B0; font-size:10px;")
        elif (self._brain._moteur_config() == "groq"
              and self._brain.personas.get("dm_prompt")):
            self.chloe_state_lbl.setText(
                "Chlo\u00e9 : colle ta cl\u00e9 API Groq gratuite "
                "(console.groq.com/keys)")
            self.chloe_state_lbl.setStyleSheet(
                "color:#FF6B2B; font-size:10px;")
        elif not (self._brain.personas.get("dm_prompt")):
            self.chloe_state_lbl.setText(
                "Chlo\u00e9 : personas non import\u00e9es \u2014 clique "
                "Importer BOT.py")
            self.chloe_state_lbl.setStyleSheet(
                "color:#FF6B2B; font-size:10px;")
        else:
            self.chloe_state_lbl.setText(
                "Chlo\u00e9 : mod\u00e8le manquant \u2014 clique "
                "T\u00e9l\u00e9charger le mod\u00e8le")
            self.chloe_state_lbl.setStyleSheet(
                "color:#FF6B2B; font-size:10px;")

    def _importer_bot(self):
        fichier, _ = QFileDialog.getOpenFileName(
            self, "Choisir ton BOT.py", "", "Python (*.py)")
        if not fichier:
            return
        try:
            res = importer_depuis_bot(fichier)
        except Exception as e:
            self.chloe_state_lbl.setText(
                "Import impossible : {}".format(str(e)[:60]))
            self.chloe_state_lbl.setStyleSheet(
                "color:#FF6B2B; font-size:10px;")
            return
        self._brain = ChloeBrain()
        self._refresh_chloe_state()
        self.chloe_config_changed.emit()
        self.chloe_state_lbl.setText(
            "Chlo\u00e9 : import\u00e9 (mod\u00e8le {})".format(
                res.get("model", "")[:40]))
        self.chloe_state_lbl.setStyleSheet(
            "color:#38E8B0; font-size:10px;")
        self._ollama_verifier()

    def _pull_modele(self):
        modele = str(self._brain.config.get("model") or "")
        if not modele:
            self.chloe_state_lbl.setText(
                "Pas de mod\u00e8le configur\u00e9 \u2014 clique Importer BOT.py")
            self.chloe_state_lbl.setStyleSheet(
                "color:#FF6B2B; font-size:10px;")
            return
        exe = shutil.which("ollama")
        if exe is None:
            self.ollama_status.setText(
                "Ollama non install\u00e9 \u2014 ollama.com/download")
            return
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        env = _env_ollama(self._brain.config)
        try:
            subprocess.Popen([exe, "pull", modele], creationflags=flags,
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, env=env)
        except OSError as e:
            self.chloe_state_lbl.setText(
                "t\u00e9l\u00e9chargement impossible : {}".format(str(e)[:60]))
            return
        self.chloe_state_lbl.setText(
            "T\u00e9l\u00e9chargement du mod\u00e8le... (plusieurs minutes, "
            "le statut passe au vert tout seul)")
        self.chloe_state_lbl.setStyleSheet(
            "color:#38BDF8; font-size:10px;")
        self._pull_timer.start()

    def _on_ollama_checked(self, en_marche, message, modele_pret):
        if getattr(self._ollama_worker, "corrected", False):
            self._brain = ChloeBrain()
            self.chloe_config_changed.emit()
        if modele_pret:
            self._pull_timer.stop()
            if not self._warm_lance:
                self._warm_lance = True
                self._warm_worker = WarmupWorker(self._brain, self)
                self._warm_worker.finished.connect(self._on_warm_done)
                self._warm_worker.start()
        self._refresh_chloe_state()
        if not en_marche:
            if message:
                self.ollama_status.setText(message)
            else:
                self.ollama_status.setText(
                    "\u00e9teint \u2014 clique Lancer Ollama")
            self.ollama_status.setStyleSheet(
                "color:#8E8E93; font-size:10px;")
        elif modele_pret:
            self.ollama_status.setText(message)
            self.ollama_status.setStyleSheet(
                "color:#38E8B0; font-size:10px;")
        else:
            self.ollama_status.setText(message)
            self.ollama_status.setToolTip(
                "Le serveur tourne mais ton mod\u00e8le n'est pas trouv\u00e9. "
                "Dans un terminal : ollama pull <nom-du-modele>")
            self.ollama_status.setStyleSheet(
                "color:#FF6B2B; font-size:10px;")

    def _on_ollama_done(self):
        if self._ollama_worker is not None:
            self._ollama_worker.deleteLater()
            self._ollama_worker = None

    def _on_warm_done(self):
        if self._warm_worker is not None:
            self._warm_worker.deleteLater()
            self._warm_worker = None

    def _ollama_lancer(self):
        exe = shutil.which("ollama")
        if exe is None:
            self.ollama_status.setText(
                "Ollama non install\u00e9 \u2014 ollama.com/download")
            self.ollama_status.setStyleSheet(
                "color:#FF6B2B; font-size:10px;")
            return
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        env = _env_ollama(getattr(self, "_brain", None)
                          and self._brain.config or None)
        try:
            subprocess.Popen([exe, "serve"], creationflags=flags,
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, env=env)
        except OSError as e:
            self.ollama_status.setText(
                "impossible de lancer : {}".format(e))
            return
        self.ollama_status.setText("d\u00e9marrage...")
        QTimer.singleShot(3000, self._ollama_verifier)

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
            if f["path"] in self._selected:
                row.setStyleSheet(
                    "QFrame { background:#0E2236;"
                    " border:1px solid #38BDF8; border-radius:8px; }")
            row.mouseReleaseEvent = (lambda event, p=f["path"]:
                                     self._toggle_select(p))
            row.mouseDoubleClickEvent = (lambda event, p=f["path"]:
                                         self._open(p))
            r, c = divmod(idx, 3)
            self.grid.addWidget(row, r, c)
        for c in range(3):
            self.grid.setColumnStretch(c, 1)


# ============================================================
# ONGLET 5 : NOVA - CHAT AVEC CHLOE / PENNY (ecrit + voix)
# Interface epuree : boutons DM / SCENARIO en haut, bulles sur
# tout l'espace, saisie en bas. La voix (TTS) est automatique.
# ============================================================
class VoiceTab(QWidget):
    CHAT_MAX = 40

    def __init__(self, budget_tab, media, home_tab, parent=None):
        super().__init__(parent)
        self._budget_tab = budget_tab
        self._media = media
        self._home_tab = home_tab
        self._media_title = ""
        self._media_playing = None
        self.chloe = ChloeBrain()
        self._chloe_mode = self.chloe.config.get("mode") \
            if self.chloe.config.get("mode") in ("dm", "scenario") \
            else "dm"
        self._chloe_worker = None
        self._tts_worker = None
        self._warm_worker = None
        self._thinking = None
        self._bubbles = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        card, cl = _card((10, 10, 10, 10))
        lay.addWidget(card)
        cl.setSpacing(6)

        # --- ligne 1 : modes DM / Scenario ---
        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        self.mode_dm_btn = QPushButton("DM")
        self.mode_scen_btn = QPushButton("SC\u00c9NARIO")
        self._mode_group = QButtonGroup(self)
        for b in (self.mode_dm_btn, self.mode_scen_btn):
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(20)
            self._mode_group.addButton(b)
        self.mode_dm_btn.setChecked(self._chloe_mode == "dm")
        self.mode_scen_btn.setChecked(self._chloe_mode == "scenario")
        self.mode_dm_btn.clicked.connect(lambda: self._set_mode("dm"))
        self.mode_scen_btn.clicked.connect(
            lambda: self._set_mode("scenario"))
        self._style_mode_buttons()
        QTimer.singleShot(2500, self._rechauffer)
        mode_row.addStretch(1)
        mode_row.addWidget(self.mode_dm_btn)
        mode_row.addWidget(self.mode_scen_btn)
        cl.addLayout(mode_row)

        # --- ligne 2 : conversation (bulles, tout l'espace) ---
        self.chat_scroll = QScrollArea()
        self.chat_scroll.setWidgetResizable(True)
        self.chat_scroll.setStyleSheet(
            "QScrollArea { background:#0A0A0C;"
            " border:1px solid rgba(255,255,255,15); border-radius:8px; }")
        chat_body = QWidget()
        chat_body.setStyleSheet("background:transparent;")
        self._chat_lay = QVBoxLayout(chat_body)
        self._chat_lay.setContentsMargins(8, 6, 8, 6)
        self._chat_lay.setSpacing(5)
        self._chat_lay.addStretch(1)
        self.chat_scroll.setWidget(chat_body)
        cl.addWidget(self.chat_scroll, 1)

        # --- ligne 3 : saisie texte ---
        self.input = QLineEdit()
        self.input.setPlaceholderText(
            "\u00c9crire \u00e0 Chlo\u00e9 puis Entr\u00e9e...")
        self.input.returnPressed.connect(self._submit)
        cl.addWidget(self.input)

    def reload_chloe(self):
        """Relit la config apres un import de BOT.py."""
        self.chloe = ChloeBrain()

    def _rechauffer(self):
        """Charge le modele en RAM avant le premier message."""
        if self._warm_worker is not None:
            return
        if not self.chloe.disponible:
            return
        self._warm_worker = WarmupWorker(self.chloe, self)
        self._warm_worker.finished.connect(self._on_warm_done)
        self._warm_worker.start()

    def _on_warm_done(self):
        if self._warm_worker is not None:
            self._warm_worker.deleteLater()
            self._warm_worker = None

    # ---------------- conversation (bulles) ----------------
    _BUBBLE_STYLES = {
        "user": ("rgba(56,189,248,26)", "rgba(56,189,248,77)", "#38BDF8"),
        "chloe": ("rgba(56,232,176,22)", "rgba(56,232,176,60)", "#38E8B0"),
        "penny": ("rgba(255,107,43,22)", "rgba(255,107,43,60)", "#FF6B2B"),
        "nova": ("#111116", "rgba(255,255,255,26)", "#8E8E93"),
    }

    def _chat_add(self, sender, text, kind):
        bg, border, tag_color = self._BUBBLE_STYLES.get(
            kind, self._BUBBLE_STYLES["nova"])
        bubble = QFrame()
        bubble.setMaximumWidth(370)
        bubble.setStyleSheet(
            "QFrame {{ background:{}; border:1px solid {};"
            " border-radius:9px; }}".format(bg, border))
        bl = QVBoxLayout(bubble)
        bl.setContentsMargins(9, 4, 9, 5)
        bl.setSpacing(1)
        tag = QLabel(sender)
        tag.setStyleSheet(
            "color:{}; font-size:9px; font-weight:600;"
            " letter-spacing:1px; border:none;".format(tag_color))
        bl.addWidget(tag)
        body = QLabel(text)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        body.setStyleSheet(
            "font-size:11px; color:rgba(255,255,255,235); border:none;")
        bl.addWidget(body)

        row = QHBoxLayout()
        row.setSpacing(0)
        if kind == "user":
            sender = "Toi" if sender == "USER" else sender
            row.addStretch(1)
            row.addWidget(bubble)
        else:
            row.addWidget(bubble)
            row.addStretch(1)
        self._chat_lay.insertLayout(self._chat_lay.count() - 1, row)
        self._bubbles.append((row, bubble))
        while len(self._bubbles) > self.CHAT_MAX:
            old_row, old_bubble = self._bubbles.pop(0)
            self._chat_lay.removeItem(old_row)
            old_bubble.deleteLater()
        sb = self.chat_scroll.verticalScrollBar()
        QTimer.singleShot(0, lambda: sb.setValue(sb.maximum()))
        return bubble

    def _chat_remove(self, bubble):
        for i, (row, b) in enumerate(self._bubbles):
            if b is bubble:
                self._chat_lay.removeItem(row)
                b.deleteLater()
                self._bubbles.pop(i)
                return

    def update_media_state(self, data):
        self._media_title = str(data.get("title") or "")
        self._media_playing = data.get("playing")

    # ---------------- voix (TTS, automatique) ----------------
    def _parler(self, texte):
        if self._tts_worker is not None:
            return
        if not TtsWorker.disponible():
            return
        self._tts_worker = TtsWorker(texte, self)
        self._tts_worker.done.connect(self._on_tts_done)
        self._tts_worker.failed.connect(self._on_tts_failed)
        self._tts_worker.finished.connect(self._on_tts_finished)
        self._tts_worker.start()

    def _on_tts_done(self):
        if self._tts_worker is not None:
            self._tts_worker.deleteLater()
            self._tts_worker = None

    def _on_tts_failed(self, _message):
        self._on_tts_done()

    def _on_tts_finished(self):
        """Securite : le thread de voix est toujours detruit APRES
        sa fin reelle (jamais pendant), sinon Qt ferme l'app."""
        if self._tts_worker is not None:
            self._tts_worker.deleteLater()
            self._tts_worker = None

    # ---------------- Chlo\u00e9 ----------------
    def _set_mode(self, mode):
        self._chloe_mode = mode
        self.chloe.definir_mode(mode)
        self._style_mode_buttons()

    def _style_mode_buttons(self):
        for b, mode in ((self.mode_dm_btn, "dm"),
                        (self.mode_scen_btn, "scenario")):
            if b.isChecked() and self._chloe_mode == mode:
                b.setStyleSheet(
                    "QPushButton { background:rgba(56,189,248,51);"
                    " color:#38BDF8; border:1px solid"
                    " rgba(56,189,248,128); border-radius:4px;"
                    " padding:0 10px; font-size:11px; font-weight:600; }")
            else:
                b.setStyleSheet(
                    "QPushButton { background:#0A0A0C; color:#8E8E93;"
                    " border:1px solid rgba(255,255,255,26);"
                    " border-radius:4px; padding:0 10px; font-size:11px; }"
                    "QPushButton:hover { color:#FFFFFF; }")

    def _ask_chloe(self, text):
        self._chat_add("USER", text, "user")
        if not self.chloe.disponible:
            self._reponse_locale(text)
            return
        self._thinking = self._chat_add(
            "NOVA", "Chlo\u00e9 r\u00e9fl\u00e9chit...", "nova")
        self._chloe_worker = ChloeWorker(self.chloe, text,
                                         self._chloe_mode, self)
        self._chloe_worker.replied.connect(self._on_chloe_reply)
        self._chloe_worker.failed.connect(self._on_chloe_fail)
        self._chloe_worker.finished.connect(self._on_chloe_done)
        self._chloe_worker.start()

    def _on_chloe_reply(self, tag, texte):
        if self._thinking is not None:
            self._chat_remove(self._thinking)
            self._thinking = None
        self._chat_add(tag, texte,
                       "penny" if tag == "PENNY" else "chloe")
        self._parler(texte)

    def _on_chloe_fail(self, message):
        if self._thinking is not None:
            self._chat_remove(self._thinking)
            self._thinking = None
        self._chat_add(
            "NOVA",
            "Chlo\u00e9 hors ligne ({}). Commandes locales actives \u2014 "
            "lance Ollama depuis l'onglet \u00c9tag\u00e8re.".format(
                message[:80]), "nova")

    def _on_chloe_done(self):
        if self._chloe_worker is not None:
            self._chloe_worker.deleteLater()
            self._chloe_worker = None

    def _reponse_locale(self, text):
        self._chat_add(
            "NOVA",
            "Ex\u00e9cut\u00e9 pour \u00ab {} \u00bb \u2014 Chlo\u00e9 est hors ligne, "
            "commandes locales actives.".format(text), "nova")

    # ---------------- saisie texte ----------------
    def _submit(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self._process(text)

    # ---------------- routeur de commandes ----------------
    def _process(self, text):
        t = (text or "").lower().strip()
        if not t:
            return
        if ("budget" in t or "solde" in t or "argent" in t):
            self._chat_add("BUDGET", self._budget_tab.budget_summary(),
                           "nova")
        elif ("pause" in t or "lecture" in t or "musique" in t):
            self._media.toggle_play()
            state = "Lecture relanc\u00e9e" if self._media_playing is False \
                else "Mis en pause"
            self._chat_add("M\u00c9DIA", "{} : {}".format(
                self._media_title or "Lecteur Windows", state), "nova")
        elif "suivant" in t:
            self._media.next_track()
            self._chat_add("M\u00c9DIA", "Piste suivante : {}".format(
                self._media_title or "en cours"), "nova")
        elif ("pr\u00e9c\u00e9dent" in t or "precedent" in t):
            self._media.prev_track()
            self._chat_add("M\u00c9DIA", "Piste pr\u00e9c\u00e9dente : {}".format(
                self._media_title or "en cours"), "nova")
        elif ("cpu" in t or "ram" in t or "pc" in t):
            self._chat_add(
                "SYST\u00c8ME",
                "RAM utilis\u00e9e : {} \u00b7 Mode Jeu actif".format(
                    self._system_ram()), "nova")
        elif ("m\u00e9t\u00e9o" in t or "meteo" in t):
            self._chat_add("M\u00c9T\u00c9O",
                           self._home_tab.weather_summary(), "nova")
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
        self.budget_tab = BudgetTab(budget)
        self.shelf_tab = ShelfTab()
        self.voice_tab = VoiceTab(self.budget_tab, media, self.home_tab)
        self.shelf_tab.chloe_config_changed.connect(
            self.voice_tab.reload_chloe)
        for tab in (self.home_tab, self.perf_tab, self.budget_tab,
                    self.shelf_tab, self.voice_tab):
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
