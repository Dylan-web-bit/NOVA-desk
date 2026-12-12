# ============================================================
# NOVA HUD - drawer.py
# Tiroir deploye 680x390, copie de la maquette
# "encoche + suivi budget courbe" (theme retro noir & bleu) :
# - Header : logo yeux bleus | titre onglet ; batterie mono,
#   epinger, micro, fermer (28x28, survol bleu/vert/orange)
# - 6 onglets : Home & Meteo, Performance, Multimedia,
#   Budget (courbe canvas), Etagere, Assistant IA
# - Dock : 6 icones rondes 38px, active = pastille blanche
# ============================================================
import datetime
import os
import subprocess
import sys

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QLinearGradient, QPainter, QPainterPath,
                           QPen)
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFileDialog, QFrame,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QProgressBar, QPushButton,
                               QScrollArea, QSlider, QStackedWidget,
                               QVBoxLayout, QWidget)

from nova.theme import MUTED
from nova.voice import WaveWidget, handle_command, VoiceWorker

# (cle, titre, sous-titre)
TABS = [
    ("home",   "Home & Meteo",               "Horloge locale & meteo du jour"),
    ("perf",   "Performance PC",             "CPU - RAM - Stockage"),
    ("media",  "Lecteur Multimédia",         "Lecteur Windows universel"),
    ("budget", "Statistiques Budget & Argent", "Suivi budget avec courbe"),
    ("shelf",  "Étagère à fichiers",         "Fichiers sous la main"),
    ("voice",  "Assistant Vocal NOVA",       "NOVA - Assistant IA & Vibe Code"),
]

GREEN = "#38E8B0"
BLUE_HEX = "#38BDF8"
ORANGE_HEX = "#FF6B2B"


def _hline(color="#1A1A20"):
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet("background:{}; border:none;".format(color))
    return line


def _card(radius=18, extra=""):
    card = QFrame()
    card.setObjectName("Card" if radius == 18 else "Card16")
    if extra:
        card.setStyleSheet(extra)
    lay = QVBoxLayout(card)
    lay.setContentsMargins(14, 12, 14, 12)
    lay.setSpacing(4)
    return card, lay


def _badge(text, object_name):
    lbl = QLabel(text)
    lbl.setObjectName(object_name)
    return lbl


def _format_money(value, currency):
    sign = "-" if value < 0 else ""
    txt = "{:,.0f}".format(abs(value)).replace(",", " ")
    if abs(value - round(value)) > 0.001:
        txt = "{:,.2f}".format(abs(value)).replace(",", " ")
    return "{}{} {}".format(sign, txt, currency)


# ============================================================
# WIDGETS DESSINES
# ============================================================
class BatteryIcon(QWidget):
    """Mini batterie du header : contour bleu, remplissage."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(16, 10)
        self._pct = None

    def set_battery(self, pct):
        self._pct = pct
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(BLUE_HEX), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, 12, 9), 2, 2)
        p.fillRect(13, 3, 2, 4, QColor(BLUE_HEX))
        if self._pct is not None:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(GREEN if self._pct >= 20 else ORANGE_HEX))
            w = 10 * max(0, min(100, self._pct)) / 100.0
            p.drawRoundedRect(QRectF(2, 2, w, 6), 1, 1)
        p.end()


class HeaderIconBtn(QWidget):
    """Bouton 28x28 du header, icone dessinee (pin / mic / close)."""

    clicked = Signal()
    toggled = Signal(bool)

    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.setFixedSize(28, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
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
            if self.kind in ("pin", "mic"):
                self._checked = not self._checked
                self.toggled.emit(self._checked)
            self.clicked.emit()
            self.update()

    def _color(self):
        if self.kind == "pin":
            return QColor(BLUE_HEX) if (self._checked or self._hover) \
                else QColor(MUTED)
        if self.kind == "mic":
            return QColor(GREEN) if (self._checked or self._hover) \
                else QColor(MUTED)
        return QColor(ORANGE_HEX) if self._hover else QColor(MUTED)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        if self._hover:
            p.setBrush(QColor("#1E1E25"))
            hover_border = {"pin": QColor(56, 189, 248, 128),
                            "mic": QColor(56, 232, 176, 128),
                            "close": QColor(255, 107, 43, 128)}
            p.setBrush(QColor("#241616" if self.kind == "close" else "#1E1E25"))
        else:
            p.setBrush(QColor("#141418"))
            hover_border = None
        p.drawRoundedRect(QRectF(0.5, 0.5, 27, 27), 8, 8)
        if hover_border is not None:
            p.setPen(QPen(hover_border[self.kind], 1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(0.5, 0.5, 27, 27), 8, 8)

        pen = QPen(self._color(), 1.8)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)

        if self.kind == "close":
            p.drawLine(10, 10, 18, 18)
            p.drawLine(18, 10, 10, 18)
        elif self.kind == "mic":
            p.drawRoundedRect(QRectF(11.5, 6, 5, 9), 2.5, 2.5)
            path = QPainterPath()
            path.moveTo(8.5, 12.5)
            path.arcTo(QRectF(8.5, 6.5, 11, 12), 180, 180)
            p.drawPath(path)
            p.drawLine(14, 18.5, 14, 21.5)
            p.drawLine(11.5, 21.5, 16.5, 21.5)
        else:  # pin
            path = QPainterPath()
            path.moveTo(14, 15.5)
            path.lineTo(14, 21)
            head = QPainterPath()
            head.moveTo(10.5, 10.5)
            head.lineTo(10.5, 8.0)
            head.cubicTo(10.5, 6.0, 17.5, 6.0, 17.5, 8.0)
            head.lineTo(17.5, 10.5)
            head.lineTo(19.0, 13.0)
            head.lineTo(9.0, 13.0)
            head.closeSubpath()
            p.drawPath(head)
            p.drawPath(path)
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
    else:  # voice
        path.addRoundedRect(QRectF(9, 2, 6, 11), 3, 3)
        path.moveTo(5, 11)
        path.arcTo(QRectF(5, 4, 14, 14), 180, 180)
        path.moveTo(12, 18)
        path.lineTo(12, 22)
    return path


class DockButton(QWidget):
    """Pastille ronde 38px : inactive grise, active fond blanc."""

    clicked = Signal()

    def __init__(self, key, tooltip, parent=None):
        super().__init__(parent)
        self.key = key
        self._active = False
        self._hover = False
        self.setToolTip(tooltip)
        self.setFixedSize(38, 38)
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
        rect = QRectF(1, 1, 36, 36)
        if self._active:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#FFFFFF"))
            p.drawEllipse(rect)
            color = QColor("#0A0A0C")
        elif self._hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 15))
            p.drawEllipse(rect)
            color = QColor("#F4F4F6")
        else:
            color = QColor(MUTED)
        pen = QPen(color, 2.0)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.save()
        p.translate(11, 11)
        p.scale(16.0 / 24.0, 16.0 / 24.0)
        p.drawPath(_dock_icon_path(self.key))
        p.restore()
        p.end()


# ============================================================
# ONGET 1 : HOME & METEO
# ============================================================
class HomeTab(QWidget):
    city_requested = Signal(str)

    CITIES = (("TNR", "Antananarivo"), ("PAR", "Paris"), ("TYO", "Tokyo"))

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        # ---- carte gauche : heure locale ----
        clock_card, clock_lay = _card()
        head = QHBoxLayout()
        lbl = QLabel("HEURE LOCALE")
        lbl.setObjectName("CardLabel")
        head.addWidget(lbl)
        head.addStretch(1)
        head.addWidget(_badge("ACTIF", "BadgeGreen"))
        clock_lay.addLayout(head)

        self.clock = QLabel("--:--:--")
        self.clock.setObjectName("MonoClock")
        clock_lay.addWidget(self.clock)
        self.date_lbl = QLabel("Chargement de la date...")
        self.date_lbl.setObjectName("Muted")
        clock_lay.addWidget(self.date_lbl)
        clock_lay.addStretch(1)

        clock_lay.addWidget(_hline("#242429"))
        foot = QHBoxLayout()
        f1 = QLabel("Repli auto souris : 0,2s")
        f1.setObjectName("Muted")
        f2 = QLabel("Ctrl+Espace")
        f2.setStyleSheet("color:{}; font-family:'JetBrains Mono','Consolas',"
                         "monospace; font-size:11px;".format(GREEN))
        foot.addWidget(f1)
        foot.addStretch(1)
        foot.addWidget(f2)
        clock_lay.addLayout(foot)
        lay.addWidget(clock_card, 1)

        # ---- carte droite : meteo ----
        w_card, w_lay = _card()
        whead = QHBoxLayout()
        whead.setSpacing(6)
        wcol = QVBoxLayout()
        wcol.setSpacing(0)
        wlbl = QLabel("MÉTÉO")
        wlbl.setObjectName("CardLabel")
        self.w_city = QLabel("Antananarivo")
        self.w_city.setStyleSheet("font-size:13px; font-weight:600;")
        wcol.addWidget(wlbl)
        wcol.addWidget(self.w_city)
        whead.addLayout(wcol, 1)
        self.city_group = QButtonGroup(self)
        self.city_group.setExclusive(True)
        self.city_buttons = {}
        for short, full in self.CITIES:
            btn = QPushButton(short)
            btn.setObjectName("CityBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(full)
            btn.clicked.connect(lambda _=False, f=full: self.city_requested.emit(f))
            self.city_group.addButton(btn)
            self.city_buttons[full] = btn
            whead.addWidget(btn)
        self.city_buttons["Antananarivo"].setChecked(True)
        w_lay.addLayout(whead)

        mid = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(0)
        self.w_temp = QLabel("--°C")
        self.w_temp.setStyleSheet(
            "font-size:28px; font-weight:700; color:{};".format(ORANGE_HEX))
        self.w_desc = QLabel("Chargement...")
        self.w_desc.setObjectName("Muted")
        col.addWidget(self.w_temp)
        col.addWidget(self.w_desc)
        mid.addLayout(col, 1)
        self.w_icon = QLabel("☁")
        self.w_icon.setFixedSize(48, 48)
        self.w_icon.setAlignment(Qt.AlignCenter)
        self.w_icon.setStyleSheet(
            "background:rgba(255,107,43,31); border:1px solid"
            " rgba(255,107,43,77); border-radius:14px; font-size:22px;"
            " color:" + ORANGE_HEX + ";")
        mid.addWidget(self.w_icon)
        w_lay.addLayout(mid)
        w_lay.addStretch(1)

        w_lay.addWidget(_hline("#242429"))
        wfoot = QHBoxLayout()
        k = QLabel("Min / Max : ")
        k.setObjectName("Muted")
        self.w_minmax = QLabel("--")
        self.w_minmax.setStyleSheet("font-weight:600;")
        hum = QLabel("Humidité --")
        hum.setObjectName("Muted")
        self.w_hum = hum
        wfoot.addWidget(k)
        wfoot.addWidget(self.w_minmax)
        wfoot.addStretch(1)
        wfoot.addWidget(hum)
        w_lay.addLayout(wfoot)
        lay.addWidget(w_card, 1)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    def _tick(self):
        now = datetime.datetime.now()
        days = ["lundi", "mardi", "mercredi", "jeudi", "vendredi",
                "samedi", "dimanche"]
        months = ["", "janvier", "février", "mars", "avril", "mai", "juin",
                  "juillet", "août", "septembre", "octobre", "novembre",
                  "décembre"]
        self.clock.setText(now.strftime("%H:%M:%S"))
        self.date_lbl.setText("{}, {} {} {}".format(
            days[now.weekday()], now.day, months[now.month], now.year))

    def update_weather(self, data):
        city = data.get("city") or "--"
        self.w_city.setText(city)
        self.w_icon.setText(data.get("icon") or "☁")
        self.w_temp.setText("{:.0f}°C".format(data.get("temp") or 0))
        self.w_desc.setText(data.get("desc") or "")
        self.w_minmax.setText("{}° / {}°".format(
            "{:.0f}".format(data["tmin"]) if data.get("tmin") is not None else "--",
            "{:.0f}".format(data["tmax"]) if data.get("tmax") is not None else "--"))
        hum = data.get("humidity")
        self.w_hum.setText("Humidité {}".format(
            "{}%".format(int(hum)) if hum is not None else "--"))
        for full, btn in self.city_buttons.items():
            btn.setChecked(full.lower() == city.lower())

    def weather_failed(self, message):
        self.w_desc.setText(message)


# ============================================================
# ONGET 2 : PERFORMANCE PC
# ============================================================
class PerfTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.game_mode = True
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # ---- barre du haut ----
        top, top_lay = _card(16)
        top_lay.setContentsMargins(14, 8, 10, 8)
        dot = QLabel("●")
        dot.setStyleSheet("color:{}; font-size:9px;".format(GREEN))
        title = QLabel("Performance CPU & RAM")
        title.setStyleSheet("font-size:12px; font-weight:500;")
        note = QLabel("• Faible impact CPU en jeu")
        note.setObjectName("Muted")
        top_lay.addWidget(dot)
        top_lay.addWidget(title)
        top_lay.addWidget(note)
        top_lay.addStretch(1)
        self.game_btn = QPushButton("Mode Jeu : ACTIF")
        self.game_btn.setObjectName("GameBtn")
        self.game_btn.setCheckable(True)
        self.game_btn.setChecked(True)
        self.game_btn.setCursor(Qt.PointingHandCursor)
        self.game_btn.toggled.connect(self._set_game_mode)
        top_lay.addWidget(self.game_btn)
        lay.addWidget(top)

        # ---- 3 cartes CPU / RAM / Disque ----
        row = QHBoxLayout()
        row.setSpacing(10)
        self.cards = {}
        defs = (
            ("cpu", "Processeur CPU", GREEN, "#38E8B0"),
            ("ram", "Mémoire RAM", ORANGE_HEX, "#FF6B2B"),
            ("disk", "Stockage NVMe", BLUE_HEX, "#38BDF8"),
        )
        for key, label, txt_color, bar_color in defs:
            card, clay = _card(16)
            clay.setContentsMargins(12, 12, 12, 12)
            kv = QHBoxLayout()
            k = QLabel(label)
            k.setObjectName("Muted")
            v = QLabel("--%")
            v.setObjectName("MonoVal")
            v.setStyleSheet("color:{};".format(txt_color))
            kv.addWidget(k)
            kv.addStretch(1)
            kv.addWidget(v)
            clay.addLayout(kv)
            big = QLabel("--")
            big.setStyleSheet("font-size:16px; font-weight:700;")
            clay.addWidget(big)
            clay.addStretch(1)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            bar.setFixedHeight(8)
            bar.setStyleSheet(
                "QProgressBar {{ background:#222229; border:none;"
                " border-radius:4px; }} QProgressBar::chunk {{ background:{};"
                " border-radius:4px; }}".format(bar_color))
            clay.addWidget(bar)
            row.addWidget(card, 1)
            self.cards[key] = {"val": v, "big": big, "bar": bar}
        lay.addLayout(row)
        lay.addStretch(1)

    def _set_game_mode(self, on):
        self.game_mode = on
        self.game_btn.setText("Mode Jeu : ACTIF" if on else "Mode Jeu : NORMAL")

    def update_stats(self, data):
        cpu = data.get("cpu")
        if cpu is not None:
            c = self.cards["cpu"]
            c["bar"].setValue(int(cpu))
            c["val"].setText("{:.0f}%".format(cpu))
            freq = data.get("freq_ghz")
            c["big"].setText("{:.2f} GHz".format(freq) if freq else "{:.0f}%".format(cpu))
        ram = data.get("ram_gb")
        total = data.get("ram_total_gb")
        if ram is not None and total:
            pct = int(ram / total * 100)
            r = self.cards["ram"]
            r["bar"].setValue(pct)
            r["val"].setText("{}%".format(pct))
            r["big"].setText("{:.1f} / {:.0f} Go".format(ram, total))
        disk = data.get("disk")
        if disk is not None:
            d = self.cards["disk"]
            d["bar"].setValue(int(disk))
            d["val"].setText("{:.0f}%".format(disk))
            used = data.get("disk_gb")
            dtot = data.get("disk_total_gb")
            d["big"].setText("{:.0f} / {:.0f} Go".format(used, dtot)
                             if used is not None and dtot else "{:.0f}%".format(disk))


# ============================================================
# ONGET 3 : LECTEUR MULTIMEDIA
# ============================================================
class MediaTab(QWidget):
    SOURCES = (
        ("Lecteur Multimédia", "Session Audio Système"),
        ("VLC", "VLC Media Player"),
        ("YouTube", "Navigateur • YouTube"),
        ("Spotify / Autre", "Application Multimédia"),
    )

    def __init__(self, media, parent=None):
        super().__init__(parent)
        self.media = media
        self._last_volume = 75
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        card, lay2 = _card()
        lay.addWidget(card)

        top = QHBoxLayout()
        lbl = QLabel("LECTEUR WINDOWS UNIVERSEL")
        lbl.setObjectName("CardLabel")
        top.addWidget(lbl)
        self.source_lbl = _badge("Lecteur Multimédia", "BadgeBlue")
        top.addWidget(self.source_lbl)
        top.addStretch(1)
        self.status_lbl = _badge("EN PAUSE", "BadgeOrange")
        top.addWidget(self.status_lbl)
        lay2.addLayout(top)

        # chips de source (visuel de la maquette)
        src_row = QHBoxLayout()
        src_row.setSpacing(6)
        src_lbl = QLabel("Logiciels :")
        src_lbl.setObjectName("Muted")
        src_row.addWidget(src_lbl)
        self.source_group = QButtonGroup(self)
        self.source_group.setExclusive(True)
        for i, (name, _t) in enumerate(self.SOURCES):
            btn = QPushButton(name)
            btn.setObjectName("SourceBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(
                lambda _=False, n=name: self.source_lbl.setText(n))
            self.source_group.addButton(btn, i)
            src_row.addWidget(btn)
        self.source_group.button(0).setChecked(True)
        src_row.addStretch(1)
        lay2.addLayout(src_row)

        mid = QHBoxLayout()
        mid.setSpacing(14)
        self.cover = QLabel("◎")
        self.cover.setFixedSize(48, 48)
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setStyleSheet(
            "background:qlineargradient(x1:0,y1:0,x2:1,y2:1,"
            " stop:0 rgba(56,189,248,64), stop:1 rgba(56,232,176,51));"
            "border:1px solid #2D2D36; border-radius:14px; font-size:20px;"
            " color:" + BLUE_HEX + ";")
        mid.addWidget(self.cover)
        info = QVBoxLayout()
        info.setSpacing(1)
        self.title = QLabel("Aucune lecture détectée")
        self.title.setStyleSheet("font-size:14px; font-weight:600;")
        self.artist = QLabel("Lance Spotify, VLC... le titre s'affiche")
        self.artist.setObjectName("Muted")
        info.addWidget(self.title)
        info.addWidget(self.artist)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        self.progress.setFixedHeight(6)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet(
            "QProgressBar { background:#23232B; border:none; border-radius:3px; }"
            "QProgressBar::chunk { background:" + BLUE_HEX +
            "; border-radius:3px; }")
        info.addWidget(self.progress)
        self.time_row = QHBoxLayout()
        self.cur_lbl = QLabel("0:00")
        self.cur_lbl.setObjectName("Mono")
        self.cur_lbl.setStyleSheet("color:#8E8E93; font-size:10px;")
        self.dur_lbl = QLabel("0:00")
        self.dur_lbl.setObjectName("Mono")
        self.dur_lbl.setStyleSheet("color:#8E8E93; font-size:10px;")
        self.time_row.addWidget(self.cur_lbl)
        self.time_row.addStretch(1)
        self.time_row.addWidget(self.dur_lbl)
        info.addLayout(self.time_row)
        mid.addLayout(info, 1)
        lay2.addLayout(mid)
        lay2.addStretch(1)

        lay2.addWidget(_hline("#242429"))
        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.prev_btn = QPushButton("⏮ Précédent")
        self.prev_btn.clicked.connect(self.media.prev_track)
        self.play_btn = QPushButton("▶ Lecture")
        self.play_btn.setObjectName("GreenBtn")
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.clicked.connect(self.media.toggle_play)
        self.next_btn = QPushButton("Suivant ⏭")
        self.next_btn.clicked.connect(self.media.next_track)
        bottom.addWidget(self.prev_btn)
        bottom.addWidget(self.play_btn)
        bottom.addWidget(self.next_btn)
        bottom.addStretch(1)
        vol_lbl = QLabel("Vol")
        vol_lbl.setObjectName("Muted")
        bottom.addWidget(vol_lbl)
        self.volume = QSlider(Qt.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(75)
        self.volume.setFixedWidth(90)
        self.volume.valueChanged.connect(self._on_volume_preview)
        self.volume.sliderReleased.connect(self._on_volume_applied)
        bottom.addWidget(self.volume)
        self.vol_val = QLabel("75%")
        self.vol_val.setObjectName("MonoVal")
        self.vol_val.setFixedWidth(32)
        self.vol_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        bottom.addWidget(self.vol_val)
        lay2.addLayout(bottom)

        if hasattr(media, "updated"):
            media.updated.connect(self.update_media)

    # ---------------- volume (touches relatives Windows) ----------------
    def _on_volume_preview(self, value):
        self.vol_val.setText("{}%".format(value))

    def _on_volume_applied(self):
        delta = self.volume.value() - self._last_volume
        self._last_volume = self.volume.value()
        if delta == 0:
            return
        steps = max(1, min(50, abs(delta) // 2))
        if delta > 0:
            self.media.volume_up(steps)
        else:
            self.media.volume_down(steps)

    # ---------------- donnees SMTC ----------------
    @staticmethod
    def _fmt_time(seconds):
        if not seconds or seconds <= 0:
            return "0:00"
        seconds = int(seconds)
        return "{}:{:02d}".format(seconds // 60, seconds % 60)

    def update_media(self, data):
        title = data.get("title")
        if title:
            self.title.setText(title)
            self.artist.setText(data.get("artist") or "")
        playing = bool(data.get("playing"))
        self.status_lbl.setText("EN LECTURE" if playing else "EN PAUSE")
        self.status_lbl.setStyleSheet(
            "background:rgba(56,232,176,38); color:{}; border:none;"
            "border-radius:9px; font-size:10px; padding:1px 8px;"
            "font-family:'JetBrains Mono','Consolas',monospace;".format(GREEN)
            if playing else
            "background:rgba(255,107,43,38); color:{}; border:none;"
            "border-radius:9px; font-size:10px; padding:1px 8px;"
            "font-family:'JetBrains Mono','Consolas',monospace;"
            .format(ORANGE_HEX))
        self.play_btn.setText("⏸ Pause" if playing else "▶ Lecture")
        pos = data.get("position")
        dur = data.get("duration")
        self.cur_lbl.setText(self._fmt_time(pos))
        self.dur_lbl.setText(self._fmt_time(dur))
        if dur and dur > 0 and pos is not None:
            self.progress.setValue(int(max(0.0, min(1.0, pos / dur)) * 1000))


# ============================================================
# ONGET 4 : BUDGET (COURBE)
# ============================================================
class CurveChart(QWidget):
    """Courbe du budget : copie du canvas de la maquette."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(130)
        self._points = [0.0]

    def set_points(self, points):
        self._points = points or [0.0]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())

        p.setPen(QPen(QColor(255, 255, 255, 13), 1))
        for i in range(1, 4):
            y = (h / 4.0) * i
            p.drawLine(0, int(y), int(w), int(y))

        pts = self._points
        min_val = min(min(pts), 0.0)
        max_val = max(max(pts), 10.0)
        span = max(max_val - min_val, 1.0)

        pad_x, pad_y = 14.0, 16.0
        plot_w = max(w - pad_x * 2, 10.0)
        plot_h = max(h - pad_y * 2, 10.0)
        coords = []
        for idx, val in enumerate(pts):
            x = w / 2.0 if len(pts) == 1 else pad_x + (idx / (len(pts) - 1.0)) * plot_w
            norm = (val - min_val) / span
            y = pad_y + (1.0 - norm) * plot_h
            coords.append((x, y))

        # aire sous la courbe
        area = QLinearGradient(0, 0, 0, h)
        area.setColorAt(0.0, QColor(56, 232, 176, 71))
        area.setColorAt(1.0, QColor(56, 232, 176, 0))
        fill = QPainterPath()
        fill.moveTo(coords[0][0], h)
        for x, y in coords:
            fill.lineTo(x, y)
        fill.lineTo(coords[-1][0], h)
        fill.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(area)
        p.drawPath(fill)

        # ligne : verte si hausse, orange si baisse
        stroke = QColor(GREEN if (len(pts) < 2 or pts[-1] >= pts[-2])
                        else ORANGE_HEX)
        line = QPainterPath()
        line.moveTo(coords[0][0], coords[0][1])
        for x, y in coords[1:]:
            line.lineTo(x, y)
        pen = QPen(stroke, 2.4)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(line)

        # points
        for idx, (x, y) in enumerate(coords):
            is_last = idx == len(coords) - 1
            r = 4.5 if is_last else 2.8
            p.setPen(QPen(stroke, 2))
            p.setBrush(stroke if is_last else QColor("#0A0A0C"))
            p.drawEllipse(QRectF(x - r, y - r, r * 2, r * 2))
        p.end()


class BudgetTab(QWidget):
    def __init__(self, budget, parent=None):
        super().__init__(parent)
        self.budget = budget
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        # ---- colonne gauche : saisie + / - ----
        left, left_lay = _card(16)
        left_lay.setContentsMargins(12, 10, 12, 10)
        left_lay.setSpacing(6)

        plus_head = QHBoxLayout()
        plus = QLabel("+ Budget / Entrée d'argent")
        plus.setStyleSheet(
            "color:{}; font-size:11px; font-weight:600;".format(GREEN))
        plus_hint = QLabel("Touche Entrée")
        plus_hint.setObjectName("Tiny")
        plus_head.addWidget(plus)
        plus_head.addStretch(1)
        plus_head.addWidget(plus_hint)
        left_lay.addLayout(plus_head)

        self.plus_input = QLineEdit()
        self.plus_input.setPlaceholderText("Montant + (ex: 50000) puis Entrée")
        self.plus_input.returnPressed.connect(self._add_income)
        left_lay.addWidget(self.plus_input)

        minus_head = QHBoxLayout()
        minus = QLabel("- Prix demandé / Dépense")
        minus.setStyleSheet(
            "color:{}; font-size:11px; font-weight:600;".format(ORANGE_HEX))
        minus_hint = QLabel("Touche Entrée")
        minus_hint.setObjectName("Tiny")
        minus_head.addWidget(minus)
        minus_head.addStretch(1)
        minus_head.addWidget(minus_hint)
        left_lay.addLayout(minus_head)

        self.minus_input = QLineEdit()
        self.minus_input.setProperty("expenseFocus", True)
        self.minus_input.setPlaceholderText("Prix - (ex: 12000) puis Entrée")
        self.minus_input.returnPressed.connect(self._add_expense)
        left_lay.addWidget(self.minus_input)

        left_lay.addWidget(_hline("#242429"))

        hist_head = QHBoxLayout()
        hist_title = QLabel("Journal")
        hist_title.setObjectName("Muted")
        hist_head.addWidget(hist_title)
        hist_head.addStretch(1)
        self.currency_box = QComboBox()
        self.currency_box.addItems(["Ar", "€", "$"])
        self.currency_box.setCurrentText(self.budget.currency)
        self.currency_box.currentTextChanged.connect(self._set_currency)
        hist_head.addWidget(self.currency_box)
        reset = QPushButton("Réinitialiser")
        reset.setObjectName("LinkBtn")
        reset.setCursor(Qt.PointingHandCursor)
        reset.clicked.connect(self.budget.reset_day)
        hist_head.addWidget(reset)
        left_lay.addLayout(hist_head)

        self.history = QListWidget()
        self.history.setFixedHeight(64)
        left_lay.addWidget(self.history, 1)
        lay.addWidget(left, 1)

        # ---- colonne droite : courbe ----
        right, right_lay = _card(16)
        right_lay.setContentsMargins(12, 10, 12, 10)
        right_lay.setSpacing(4)
        rhead = QHBoxLayout()
        rtitle = QLabel("Courbe de suivi du budget")
        rtitle.setStyleSheet("font-size:12px; font-weight:500;")
        rhead.addWidget(rtitle)
        rhead.addStretch(1)
        self.trend_badge = _badge("• Stable", "BadgeGray")
        rhead.addWidget(self.trend_badge)
        right_lay.addLayout(rhead)

        chart_box = QFrame()
        chart_box.setStyleSheet(
            "background:#0D0D10; border:1px solid #1E1E25; border-radius:12px;")
        chart_lay = QVBoxLayout(chart_box)
        chart_lay.setContentsMargins(2, 2, 2, 2)
        self.chart = CurveChart()
        chart_lay.addWidget(self.chart)
        right_lay.addWidget(chart_box, 1)

        foot = QHBoxLayout()
        bal_lbl = QLabel("Solde actuel : ")
        bal_lbl.setObjectName("Muted")
        self.balance_lbl = QLabel("0 Ar")
        self.balance_lbl.setStyleSheet(
            "color:{}; font-weight:700;".format(GREEN))
        spent_lbl = QLabel("Dépensé : ")
        spent_lbl.setObjectName("Muted")
        self.spent_lbl = QLabel("0 Ar")
        self.spent_lbl.setStyleSheet(
            "color:{}; font-weight:700;".format(ORANGE_HEX))
        foot.addWidget(bal_lbl)
        foot.addWidget(self.balance_lbl)
        foot.addStretch(1)
        foot.addWidget(spent_lbl)
        foot.addWidget(self.spent_lbl)
        right_lay.addLayout(foot)
        lay.addWidget(right, 1)

        self.budget.changed.connect(self.refresh)
        self.refresh()

    # ---------------- actions ----------------
    @staticmethod
    def _parse(text):
        try:
            value = float(str(text).replace(",", ".").replace(" ", ""))
        except ValueError:
            return 0.0
        return value if value > 0 else 0.0

    def _add_income(self):
        value = self._parse(self.plus_input.text())
        if value > 0:
            self.budget.add_income(value)
            self.plus_input.clear()

    def _add_expense(self):
        value = self._parse(self.minus_input.text())
        if value > 0:
            self.budget.add_expense(value)
            self.minus_input.clear()

    def _set_currency(self, currency):
        self.budget.set_currency(currency)

    # ---------------- affichage ----------------
    def refresh(self):
        cur = self.budget.currency
        balance = self.budget.balance()
        spent = self.budget.spent()

        self.history.clear()
        entries = self.budget.entries()
        if not entries:
            QListWidgetItem("Aucune opération enregistrée.", self.history)
        else:
            for entry in entries[:8]:
                delta = float(entry["delta"])
                sign = "+" if delta >= 0 else ""
                QListWidgetItem("{} {}   {}{} {}".format(
                    entry["label"], entry["time"], sign,
                    "{:,.0f}".format(abs(delta)).replace(",", " "), cur),
                    self.history)

        self.balance_lbl.setText(_format_money(balance, cur))
        self.balance_lbl.setStyleSheet(
            "color:{}; font-weight:700;".format(
                GREEN if balance >= 0 else ORANGE_HEX))
        self.spent_lbl.setText(_format_money(spent, cur))

        trend = self.budget.trend()
        if trend == "up":
            self.trend_badge.setText("↗ En hausse")
            self.trend_badge.setStyleSheet(
                "background:rgba(56,232,176,38); color:{}; border:none;"
                "border-radius:9px; font-size:10px; padding:1px 8px;"
                "font-family:'JetBrains Mono','Consolas',monospace;".format(GREEN))
        elif trend == "down":
            self.trend_badge.setText("↘ En baisse")
            self.trend_badge.setStyleSheet(
                "background:rgba(255,107,43,38); color:{}; border:none;"
                "border-radius:9px; font-size:10px; padding:1px 8px;"
                "font-family:'JetBrains Mono','Consolas',monospace;"
                .format(ORANGE_HEX))
        else:
            self.trend_badge.setText("• Stable")
            self.trend_badge.setStyleSheet(
                "background:#242429; color:#A1A1AA; border:none;"
                "border-radius:9px; font-size:10px; padding:1px 8px;"
                "font-family:'JetBrains Mono','Consolas',monospace;")

        self.chart.set_points(self.budget.points())


# ============================================================
# ONGET 5 : ETAGERE A FICHIERS
# ============================================================
class ShelfTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._paths = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        self.drop_zone = QFrame()
        self.drop_zone.setObjectName("DropZone")
        self.drop_zone.setStyleSheet(
            "QFrame#DropZone { background:rgba(20,20,24,207);"
            " border:2px dashed #34343E; border-radius:16px; }"
            "QFrame#DropZone:hover { border-color:" + GREEN + "; }")
        dz_lay = QHBoxLayout(self.drop_zone)
        dz_lay.setContentsMargins(14, 12, 12, 12)
        col = QVBoxLayout()
        col.setSpacing(0)
        t = QLabel("Étagère temporaire de fichiers")
        t.setStyleSheet("font-size:12px; font-weight:500;")
        hint = QLabel("Glissez-déposez des fichiers ici ou ajoutez un raccourci rapide.")
        hint.setObjectName("Muted")
        col.addWidget(t)
        col.addWidget(hint)
        dz_lay.addLayout(col, 1)
        add = QPushButton("+ Ajouter fichier")
        add.setObjectName("ShelfAdd")
        add.setCursor(Qt.PointingHandCursor)
        add.clicked.connect(self._browse)
        dz_lay.addWidget(add)
        lay.addWidget(self.drop_zone)

        self.list = QListWidget()
        self.list.setViewMode(QListWidget.ListMode)
        self.list.setFlow(QListWidget.TopToBottom)
        self.list.setAcceptDrops(True)
        self.list.setDragEnabled(False)
        self.list.itemDoubleClicked.connect(self._open)
        self.list.itemClicked.connect(self._maybe_open)
        lay.addWidget(self.list, 1)

        self.setAcceptDrops(True)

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
    def _add_path(self, path):
        if not path or path in self._paths:
            return
        self._paths.append(path)
        QListWidgetItem("  {}".format(os.path.basename(path)), self.list)
        self.list.item(self.list.count() - 1).setToolTip(path)

    def _browse(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Choisir des fichiers")
        for f in files:
            self._add_path(f)

    def _clear(self):
        self._paths.clear()
        self.list.clear()

    def _maybe_open(self, item):
        self._open(item)

    def _open(self, item):
        index = self.list.row(item)
        if not (0 <= index < len(self._paths)):
            return
        path = self._paths[index]
        try:
            if sys.platform == "win32":
                os.startfile(path)  # noqa: S606
            else:
                subprocess.Popen(["xdg-open", path],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        except OSError:
            pass


# ============================================================
# ONGET 6 : ASSISTANT IA / VOCAL
# ============================================================
class VoiceTab(QWidget):
    listening_changed = Signal(bool)

    def __init__(self, budget, media, parent=None):
        super().__init__(parent)
        self.budget = budget
        self.media = media
        self._continuous = False
        self._worker = None
        self._messages = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        card, lay2 = _card()
        card_lay = QVBoxLayout()
        lay.addWidget(card)

        head = QHBoxLayout()
        self.dot = QLabel("●")
        self.dot.setStyleSheet("color:{}; font-size:10px;".format(BLUE_HEX))
        title = QLabel("NOVA • Assistant IA & Vibe Code")
        title.setStyleSheet("font-size:12px; font-weight:600;")
        head.addWidget(self.dot)
        head.addWidget(title)
        head.addStretch(1)
        self.mic_btn = QPushButton("🎙 Parler")
        self.mic_btn.setObjectName("SpeakBtn")
        self.mic_btn.setCheckable(True)
        self.mic_btn.setCursor(Qt.PointingHandCursor)
        self.mic_btn.toggled.connect(self._toggle_mic)
        head.addWidget(self.mic_btn)
        card_lay.addLayout(head)

        wave_box = QFrame()
        wave_box.setStyleSheet(
            "background:#0D0D10; border:1px solid #202028; border-radius:10px;")
        wave_lay = QVBoxLayout(wave_box)
        wave_lay.setContentsMargins(6, 3, 6, 3)
        self.wave = WaveWidget()
        wave_lay.addWidget(self.wave)
        card_lay.addWidget(wave_box)

        self.feed_box = QScrollArea()
        self.feed_box.setWidgetResizable(True)
        self.feed_box.setMaximumHeight(84)
        self.feed_box.setStyleSheet(
            "QScrollArea { background:#0D0D10; border:1px solid #1F1F27;"
            " border-radius:10px; }")
        feed_holder = QWidget()
        self.feed_lay = QVBoxLayout(feed_holder)
        self.feed_lay.setContentsMargins(8, 6, 8, 6)
        self.feed_lay.setSpacing(2)
        self.feed_lay.addStretch(1)
        self.feed_box.setWidget(feed_holder)
        card_lay.addWidget(self.feed_box)

        prompt_row = QHBoxLayout()
        prompt_row.setSpacing(8)
        self.prompt = QLineEdit()
        self.prompt.setPlaceholderText(
            "Écrire une question, demande ou instruction à NOVA...")
        self.prompt.returnPressed.connect(self._submit)
        prompt_row.addWidget(self.prompt, 1)
        send = QPushButton("Envoyer")
        send.setObjectName("BlueBtn")
        send.setCursor(Qt.PointingHandCursor)
        send.clicked.connect(self._submit)
        prompt_row.addWidget(send)
        card_lay.addLayout(prompt_row)

        lay2.addLayout(card_lay)
        self.add_message("NOVA", "Prêt à répondre, analyser ou exécuter "
                         "une commande. Écrivez ou parlez.")

    # ---------------- messages ----------------
    def add_message(self, sender, text, is_user=False):
        self._messages.append((sender, text, is_user))
        self._messages = self._messages[-8:]
        while self.feed_lay.count() > 1:
            item = self.feed_lay.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for sender_text, msg_text, user in self._messages:
            scolor = GREEN if user else BLUE_HEX
            tcolor = "#F4F4F6" if user else "#A1A1AA"
            lbl = QLabel("<b style=\"color:{}; font-family:'JetBrains Mono',"
                         "'Consolas',monospace;\">{} :</b> <span style=\"color:{};"
                         "\">{}</span>".format(scolor, sender_text, tcolor,
                                               msg_text))
            lbl.setWordWrap(True)
            lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.feed_lay.insertWidget(self.feed_lay.count() - 1, lbl)
        sb = self.feed_box.verticalScrollBar()
        QTimer.singleShot(0, lambda: sb.setValue(sb.maximum()))

    def _submit(self):
        text = self.prompt.text().strip()
        if not text:
            return
        self.prompt.clear()
        self.add_message("Vous", text, is_user=True)
        reply = handle_command(text, self.budget, self.media)
        self.add_message("NOVA", reply)

    # ---------------- micro ----------------
    def set_level(self, level):
        self.wave.set_level(level)

    def set_active(self, on):
        self.dot.setStyleSheet(
            "color:{}; font-size:10px;".format(GREEN if on else BLUE_HEX))

    def _toggle_mic(self, on):
        self._continuous = on
        self.mic_btn.setText("🎙 Écoute..." if on else "🎙 Parler")
        self.set_active(on)
        self.listening_changed.emit(on)
        if on and not (self._worker and self._worker.isRunning()):
            self._start_dictation()

    def _start_dictation(self):
        self._worker = VoiceWorker()
        self._worker.transcript.connect(self._on_transcript)
        self._worker.failed.connect(self._on_fail)
        self._worker.finished.connect(self._on_done)
        self._worker.start()

    def _on_transcript(self, text):
        self.add_message("Vous (Vocal)", text, is_user=True)
        self.add_message("NOVA", handle_command(text, self.budget, self.media))

    def _on_fail(self, message):
        self.add_message("NOVA", message)
        self._continuous = False
        self.mic_btn.setChecked(False)

    def _on_done(self):
        if self._continuous:
            QTimer.singleShot(600, self._start_dictation)


# ============================================================
# CONTENEUR PRINCIPAL DU TIROIR
# ============================================================
class Drawer(QWidget):
    pin_changed = Signal(bool)
    listening_changed = Signal(bool)
    city_requested = Signal(str)
    closed = Signal()

    def __init__(self, budget, media, parent=None):
        super().__init__(parent)
        self.setFixedSize(680, 390)
        self.setObjectName("Drawer")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---------- header ----------
        header = QWidget()
        header.setStyleSheet("background:#0D0D10;")
        head_lay = QHBoxLayout(header)
        head_lay.setContentsMargins(16, 10, 12, 10)
        head_lay.setSpacing(10)

        from nova.eyes_widget import RetroLogo
        head_lay.addWidget(RetroLogo())
        name = QLabel("NOVA")
        name.setObjectName("HeaderTitle")
        head_lay.addWidget(name)
        sep = QLabel("|")
        sep.setStyleSheet("color:#3A3A44;")
        head_lay.addWidget(sep)
        self.tab_title = QLabel("Home & Meteo")
        self.tab_title.setObjectName("HeaderSub")
        head_lay.addWidget(self.tab_title)
        head_lay.addStretch(1)

        battery_pill = QFrame()
        battery_pill.setObjectName("BatteryPill")
        bat_lay = QHBoxLayout(battery_pill)
        bat_lay.setContentsMargins(10, 3, 8, 3)
        bat_lay.setSpacing(5)
        self.battery_lbl = QLabel("--%")
        self.battery_lbl.setObjectName("BatteryGreen")
        self.battery_icon = BatteryIcon()
        bat_lay.addWidget(self.battery_lbl)
        bat_lay.addWidget(self.battery_icon)
        head_lay.addWidget(battery_pill)

        self.pin_btn = HeaderIconBtn("pin")
        self.pin_btn.setToolTip("Épingler NOVA (empêche la fermeture auto)")
        self.pin_btn.toggled.connect(
            lambda checked: self.pin_changed.emit(checked))
        head_lay.addWidget(self.pin_btn)

        self.mic_btn = HeaderIconBtn("mic")
        self.mic_btn.setToolTip("Basculer l'état écoute micro")
        self.mic_btn.toggled.connect(self._toggle_header_mic)
        head_lay.addWidget(self.mic_btn)

        self.close_btn = HeaderIconBtn("close")
        self.close_btn.setToolTip("Réduire en encoche")
        self.close_btn.clicked.connect(self.closed.emit)
        head_lay.addWidget(self.close_btn)
        root.addWidget(header)
        root.addWidget(_hline("#1A1A20"))

        # ---------- onglets ----------
        body = QWidget()
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(16, 10, 16, 6)
        body_lay.setSpacing(6)
        self.stack = QStackedWidget()
        body_lay.addWidget(self.stack, 1)

        self.home_tab = HomeTab()
        self.perf_tab = PerfTab()
        self.media_tab = MediaTab(media)
        self.budget_tab = BudgetTab(budget)
        self.shelf_tab = ShelfTab()
        self.voice_tab = VoiceTab(budget, media)
        for tab in (self.home_tab, self.perf_tab, self.media_tab,
                    self.budget_tab, self.shelf_tab, self.voice_tab):
            self.stack.addWidget(tab)

        # ---------- dock ----------
        dock_row = QHBoxLayout()
        dock_row.setSpacing(12)
        dock_row.addStretch(1)
        self._dock_btns = {}
        for index, (key, name_tab, subtitle) in enumerate(TABS):
            btn = DockButton(key, "{} — {}".format(name_tab, subtitle))
            btn.clicked.connect(lambda _=None, i=index, n=name_tab:
                                self._select_tab(i, n))
            dock_row.addWidget(btn)
            self._dock_btns[key] = btn
        dock_row.addStretch(1)
        nav = QWidget()
        nav.setStyleSheet("border-top:1px solid #18181E;")
        nav_lay = QHBoxLayout(nav)
        nav_lay.setContentsMargins(16, 6, 16, 8)
        nav_lay.addLayout(dock_row)
        body_lay.addWidget(nav)
        root.addWidget(body, 1)

        self._select_tab(0, "Home & Meteo")
        self.home_tab.city_requested.connect(self.city_requested)
        self.voice_tab.listening_changed.connect(self.listening_changed)

    # ---------------- navigation ----------------
    def _select_tab(self, index, title):
        self.stack.setCurrentIndex(index)
        self.tab_title.setText(title)
        for i, (key, _n, _s) in enumerate(TABS):
            self._dock_btns[key].set_active(i == index)

    def _toggle_header_mic(self, on):
        if self.voice_tab.mic_btn.isChecked() != on:
            self.voice_tab.mic_btn.setChecked(on)
        else:
            self.voice_tab.listening_changed.emit(on)

    # ---------------- batterie ----------------
    def set_battery(self, data):
        bat = data.get("battery")
        lbl = self.battery_lbl
        if bat is None:
            lbl.setText("")
            self.battery_icon.set_battery(None)
            return
        lbl.setText("{:.0f}%".format(bat))
        lbl.setObjectName("BatteryGreen" if bat >= 20 else "BatteryOrange")
        lbl.setStyleSheet("")
        self.battery_icon.set_battery(bat)
