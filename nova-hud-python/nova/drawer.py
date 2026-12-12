# ============================================================
# NOVA HUD - drawer.py
# Tiroir deploye 700x348, reproduit la maquette HTML :
# - En-tete : badge NOVA (2 points) + titre | sous-titre ;
#   a droite : badge Zero Lag, batterie + icone, epingle, X
# - 6 onglets bento (cartes #141418, radius 16)
# - Toggles iOS orange, segmente 24h/12h, dock pilule rond
# ============================================================
import datetime
import os
import subprocess
import sys

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QDrag, QLinearGradient, QPainter,
                           QPainterPath, QPen)
from PySide6.QtWidgets import (
    QButtonGroup, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
    QProgressBar, QPushButton, QSlider, QStackedWidget, QVBoxLayout, QWidget,
)

from nova.budget_manager import BudgetManager
from nova.theme import ACCENT, ORANGE, RED
from nova.voice import WaveWidget, handle_command, VoiceWorker
from nova.win_tools import boost_ram

# (cle, titre, sous-titre, icone)
TABS = [
    ("home",   "Home",    "Heure locale & Meteo",            "\u2302"),
    ("perf",   "Systeme", "Performance CPU & RAM",           "\u25a4"),
    ("media",  "Media",   "Lecteur multimedia Windows",      "\u266b"),
    ("budget", "Budget",  "Suivi financier & Statistiques",  "\u25b2"),
    ("shelf",  "Etagere", "Fichiers sous la main",           "\u25a3"),
    ("voice",  "NOVA",    "Assistant vocal (fr-FR)",         "\u25c9"),
]


def _sep_label():
    sep = QLabel("|")
    sep.setStyleSheet("color:rgba(255,255,255,64); font-size:12px;")
    return sep


def _hline():
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet("background:rgba(255,255,255,15); border:none;")
    return line


class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")


def _card():
    card = Card()
    lay = QVBoxLayout(card)
    lay.setContentsMargins(14, 12, 14, 12)
    lay.setSpacing(4)
    return card, lay


# ------------------------------------------------------------
# Toggle iOS orange (pilule + bouton blanc)
# ------------------------------------------------------------
class TogglePill(QWidget):
    toggled = Signal(bool)

    def __init__(self, on=False, parent=None):
        super().__init__(parent)
        self.setFixedSize(38, 22)
        self._on = on
        self.setCursor(Qt.PointingHandCursor)

    def isChecked(self):
        return self._on

    def set_checked(self, on):
        self._on = on
        self.update()

    def mousePressEvent(self, event):
        self._on = not self._on
        self.toggled.emit(self._on)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FF6B2B") if self._on else QColor("#2A2A32"))
        p.drawRoundedRect(QRectF(0, 0, 38, 22), 11, 11)
        p.setBrush(QColor("#FFFFFF"))
        x = 18.0 if self._on else 2.0
        p.drawEllipse(QRectF(x, 2, 18, 18))
        p.end()


# ------------------------------------------------------------
# Badge NOVA : petit cadre avec 2 points lumineux
# ------------------------------------------------------------
class NovaBadge(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(30, 22)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor(255, 255, 255, 26))
        p.setBrush(QColor("#16161C"))
        p.drawRoundedRect(QRectF(0.5, 0.5, 29, 21), 6, 6)
        p.setPen(Qt.NoPen)
        for x in (8, 18):
            p.setBrush(QColor("#38E8B0"))
            p.drawEllipse(QRectF(x, 8, 6, 6))
        p.end()


# ------------------------------------------------------------
# Icone batterie dessinee (contour + remplissage vert/orange)
# ------------------------------------------------------------
class BatteryIcon(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(22, 12)
        self._pct = None

    def set_battery(self, pct):
        self._pct = pct
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(255, 255, 255, 100), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, 18, 11), 3, 3)
        p.fillRect(19, 4, 2, 4, QColor(255, 255, 255, 100))
        if self._pct is not None:
            color = QColor("#38E8B0") if self._pct >= 20 else QColor("#FF6B2B")
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(2, 2, 15 * max(0, min(100, self._pct))
                                     / 100.0, 8), 1, 1)
        p.end()


# ============================================================
# ONGET 1 : HOME & METEO
# ============================================================
class HomeTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        # ---- carte gauche (7/12) : horloge ----
        clock_card, clock_lay = _card()
        head = QHBoxLayout()
        lbl = QLabel("Horloge systeme")
        lbl.setObjectName("Muted")
        head.addWidget(lbl)
        head.addStretch(1)
        seg = QFrame()
        seg.setStyleSheet(
            "background:#0A0A0C; border:1px solid rgba(255,255,255,26);"
            "border-radius:8px;")
        seg_lay = QHBoxLayout(seg)
        seg_lay.setContentsMargins(2, 1, 2, 1)
        seg_lay.setSpacing(2)
        self.fmt24 = QPushButton("24h")
        self.fmt12 = QPushButton("12h")
        for b in (self.fmt24, self.fmt12):
            b.setObjectName("SegBtn")
            b.setCheckable(True)
            b.setFixedHeight(18)
            seg_lay.addWidget(b)
        self._fmt_group = QButtonGroup(self)
        self._fmt_group.setExclusive(True)
        self._fmt_group.addButton(self.fmt24)
        self._fmt_group.addButton(self.fmt12)
        self.fmt24.setChecked(True)
        head.addWidget(seg)
        clock_lay.addLayout(head)

        self.clock = QLabel("--:--:--")
        self.clock.setObjectName("MonoClock")
        clock_lay.addWidget(self.clock)
        self.date_lbl = QLabel("")
        self.date_lbl.setObjectName("Muted")
        clock_lay.addWidget(self.date_lbl)
        clock_lay.addStretch(1)

        clock_lay.addWidget(_hline())
        opts = QHBoxLayout()
        opts.setSpacing(6)
        opts.addWidget(QLabel("Secondes"))
        self.seconds_toggle = TogglePill(on=True)
        opts.addWidget(self.seconds_toggle)
        opts.addStretch(1)
        opts.addWidget(QLabel("Date"))
        self.date_toggle = TogglePill(on=True)
        opts.addWidget(self.date_toggle)
        clock_lay.addLayout(opts)
        lay.addWidget(clock_card, 7)

        # ---- carte droite (5/12) : meteo ----
        w_card, w_lay = _card()
        whead = QHBoxLayout()
        wlbl = QLabel("Meteo Locale")
        wlbl.setObjectName("Muted")
        whead.addWidget(wlbl)
        whead.addStretch(1)
        self.w_city = QLabel("--")
        self.w_city.setStyleSheet(
            "color:#38E8B0; font-size:11px; font-weight:600;")
        whead.addWidget(self.w_city)
        w_lay.addLayout(whead)

        mid = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(0)
        self.w_temp = QLabel("--")
        self.w_temp.setStyleSheet("font-size:26px; font-weight:700;")
        self.w_desc = QLabel("Chargement...")
        self.w_desc.setObjectName("Muted")
        col.addWidget(self.w_temp)
        col.addWidget(self.w_desc)
        mid.addLayout(col, 1)
        self.w_icon = QLabel("\u2601")
        self.w_icon.setFixedSize(46, 46)
        self.w_icon.setAlignment(Qt.AlignCenter)
        self.w_icon.setStyleSheet(
            "background:#1E1E24; border:1px solid rgba(255,255,255,26);"
            "border-radius:14px; font-size:22px;")
        mid.addWidget(self.w_icon)
        w_lay.addLayout(mid)
        w_lay.addStretch(1)

        w_lay.addWidget(_hline())
        self.w_minmax = self._kv_row(w_lay, "Min / Max")
        self.w_extra = self._kv_row(w_lay, "Humidite & Vent")
        lay.addWidget(w_card, 5)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    @staticmethod
    def _kv_row(parent_lay, key):
        row = QHBoxLayout()
        k = QLabel(key)
        k.setObjectName("Muted")
        v = QLabel("--")
        v.setStyleSheet("font-weight:600;")
        row.addWidget(k)
        row.addStretch(1)
        row.addWidget(v)
        parent_lay.addLayout(row)
        return v

    def _tick(self):
        now = datetime.datetime.now()
        days = ["lundi", "mardi", "mercredi", "jeudi", "vendredi",
                "samedi", "dimanche"]
        months = ["", "janvier", "fevrier", "mars", "avril", "mai", "juin",
                  "juillet", "aout", "septembre", "octobre", "novembre",
                  "decembre"]
        if self.date_toggle.isChecked():
            self.date_lbl.setText("{}, {} {} {}".format(
                days[now.weekday()].capitalize(), now.day,
                months[now.month], now.year))
        else:
            self.date_lbl.setText("")
        if self.seconds_toggle.isChecked():
            fmt = "%H:%M:%S" if self.fmt24.isChecked() else "%I:%M:%S %p"
        else:
            fmt = "%H:%M" if self.fmt24.isChecked() else "%I:%M %p"
        self.clock.setText(now.strftime(fmt))

    def update_weather(self, data):
        self.w_city.setText(data.get("city") or "--")
        self.w_icon.setText(data.get("icon") or "\u2601")
        self.w_temp.setText("{:.0f}\u00b0C".format(data.get("temp") or 0))
        self.w_desc.setText(data.get("desc") or "")
        self.w_minmax.setText("{}\u00b0 / {}\u00b0".format(
            "{:.0f}".format(data["tmin"]) if data.get("tmin") is not None else "--",
            "{:.0f}".format(data["tmax"]) if data.get("tmax") is not None else "--"))
        hum = data.get("humidity")
        wind = data.get("wind")
        self.w_extra.setText("{}{}{} km/h".format(
            "{} %".format(int(hum)) if hum is not None else "--",
            " \u00b7 " if hum is not None and wind is not None else " \u00b7 ",
            "{:.0f}".format(wind) if wind is not None else "--"))

    def weather_failed(self, message):
        self.w_desc.setText(message)


# ============================================================
# ONGET 2 : PERFORMANCE PC
# ============================================================
class PerfTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.game_mode = False
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        # ---- carte gauche : jauges ----
        left, left_lay = _card()
        head = QHBoxLayout()
        t = QLabel("Moniteur Systeme Temps Reel")
        t.setStyleSheet("font-size:12px; font-weight:600;")
        head.addWidget(t)
        head.addStretch(1)
        fps = QLabel("pause auto quand reduit")
        fps.setObjectName("AccentSmall")
        head.addWidget(fps)
        left_lay.addLayout(head)

        self.bars = {}
        self.vals = {}
        bars_def = (
            ("Processeur (CPU)", "cpu",
             "qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #38E8B0, stop:1 #00F0FF)"),
            ("Memoire Vive (RAM)", "ram",
             "qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #FF6B2B, stop:1 #FF9F43)"),
            ("Carte Graphique (GPU) / Disque", "gpu", "#8A2BE2"),
        )
        for label, key, color in bars_def:
            row = QVBoxLayout()
            row.setSpacing(2)
            kv = QHBoxLayout()
            k = QLabel(label)
            k.setObjectName("Muted")
            v = QLabel("--")
            v.setObjectName("MonoVal")
            kv.addWidget(k)
            kv.addStretch(1)
            kv.addWidget(v)
            row.addLayout(kv)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            bar.setFixedHeight(8)
            bar.setStyleSheet(
                "QProgressBar {{ background:#0A0A0C;"
                "border:1px solid rgba(255,255,255,13); border-radius:4px; }}"
                "QProgressBar::chunk {{ background:{}; border-radius:4px; }}"
                .format(color))
            row.addWidget(bar)
            left_lay.addLayout(row)
            self.bars[key] = bar
            self.vals[key] = v
        left_lay.addStretch(1)
        lay.addWidget(left, 7)

        # ---- carte droite : optimisation ----
        right, right_lay = _card()
        t2 = QLabel("Optimisation NOVA")
        t2.setStyleSheet("font-size:12px; font-weight:600;")
        right_lay.addWidget(t2)
        desc = QLabel("Coupe les animations en arriere-plan quand l'encoche "
                      "est fermee pour preserver 100 % des performances en jeu.")
        desc.setObjectName("Muted")
        desc.setWordWrap(True)
        right_lay.addWidget(desc)
        right_lay.addStretch(1)

        box = QFrame()
        box.setStyleSheet(
            "background:#0A0A0C; border:1px solid rgba(255,255,255,26);"
            "border-radius:12px;")
        box_lay = QHBoxLayout(box)
        box_lay.setContentsMargins(10, 8, 10, 8)
        col = QVBoxLayout()
        col.setSpacing(0)
        name = QLabel("Mode Jeu (Zero Lag)")
        name.setStyleSheet("font-size:12px; font-weight:600;")
        sub = QLabel("Priorite FPS activee")
        sub.setObjectName("AccentSmall")
        col.addWidget(name)
        col.addWidget(sub)
        box_lay.addLayout(col, 1)
        self.game_toggle = TogglePill(on=False)
        self.game_toggle.toggled.connect(self._set_game_mode)
        box_lay.addWidget(self.game_toggle)
        right_lay.addWidget(box)

        self.boost_btn = QPushButton("\u26a1 Liberer la memoire cache")
        self.boost_btn.setObjectName("SoftBtn")
        self.boost_btn.clicked.connect(self._boost)
        right_lay.addWidget(self.boost_btn)
        lay.addWidget(right, 5)

    def _set_game_mode(self, on):
        self.game_mode = on

    def update_stats(self, data):
        cpu = data.get("cpu") or 0
        ram = data.get("ram_gb")
        total = data.get("ram_total_gb")
        self.bars["cpu"].setValue(int(cpu))
        self.vals["cpu"].setText("{:.0f}%".format(cpu))
        if ram is not None and total:
            pct = int(ram / total * 100)
            self.bars["ram"].setValue(pct)
            self.vals["ram"].setText("{:.1f} / {:.0f} Go ({}%)".format(
                ram, total, pct))
        disk = data.get("disk")
        temp = data.get("temp")
        if disk is not None:
            self.bars["gpu"].setValue(int(disk))
        txt = []
        txt.append("{:.0f}%".format(disk) if disk is not None else "--")
        txt.append("{:.0f}\u00b0C".format(temp) if temp is not None else "--")
        self.vals["gpu"].setText(" \u00b7 ".join(txt))
        if not self.game_mode:
            pass  # courbes retirees : jauges suffisent (maquette)

    def _boost(self):
        freed = boost_ram()
        self.boost_btn.setText("\u26a1 Memoire liberee ({} processus)"
                               .format(freed))


# ============================================================
# ONGET 3 : LECTEUR MULTIMEDIA
# ============================================================
class MediaTab(QWidget):
    def __init__(self, media, parent=None):
        super().__init__(parent)
        self.media = media
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        card, lay2 = _card()
        lay.addWidget(card)

        top = QHBoxLayout()
        top.setSpacing(14)
        self.cover = QLabel("\u266a")
        self.cover.setFixedSize(58, 58)
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setStyleSheet(
            "background:qlineargradient(x1:0,y1:0,x2:1,y2:1,"
            " stop:0 #FF6B2B, stop:0.5 #8A2BE2, stop:1 #38E8B0);"
            "border-radius:14px; font-size:26px; color:#FFFFFF;")
        top.addWidget(self.cover)

        info = QVBoxLayout()
        info.setSpacing(1)
        chips = QHBoxLayout()
        chips.setSpacing(6)
        chip = QLabel("LECTEUR WINDOWS")
        chip.setStyleSheet(
            "background:rgba(255,255,255,26); color:#38E8B0; font-size:9px;"
            "font-weight:700; padding:1px 8px; border-radius:8px;")
        self.status_lbl = QLabel("En pause")
        self.status_lbl.setObjectName("Muted")
        chips.addWidget(chip)
        chips.addWidget(self.status_lbl)
        chips.addStretch(1)
        info.addLayout(chips)
        self.title = QLabel("Aucune lecture detectee")
        self.title.setStyleSheet("font-size:15px; font-weight:700;")
        self.artist = QLabel("Lance Spotify, VLC... le titre s'affiche")
        self.artist.setObjectName("Muted")
        info.addWidget(self.title)
        info.addWidget(self.artist)
        top.addLayout(info, 1)
        lay2.addLayout(top)
        lay2.addStretch(1)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        self.progress.setFixedHeight(6)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet(
            "QProgressBar { background:#0A0A0C; border:none; border-radius:3px; }"
            "QProgressBar::chunk { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            " stop:0 #FF6B2B, stop:1 #38E8B0); border-radius:3px; }")
        lay2.addWidget(self.progress)
        times = QHBoxLayout()
        self.cur_lbl = QLabel("00:00")
        self.cur_lbl.setObjectName("MonoMuted")
        self.dur_lbl = QLabel("00:00")
        self.dur_lbl.setObjectName("MonoMuted")
        times.addWidget(self.cur_lbl)
        times.addStretch(1)
        times.addWidget(self.dur_lbl)
        lay2.addLayout(times)

        controls = QHBoxLayout()
        controls.addStretch(1)
        self.prev_btn = self._flat_btn("\u23ee")
        self.prev_btn.clicked.connect(self.media.prev_track)
        self.play_btn = QPushButton("\u25b6")
        self.play_btn.setObjectName("PlayBtn")
        self.play_btn.setFixedSize(44, 44)
        self.play_btn.clicked.connect(self.media.toggle_play)
        self.next_btn = self._flat_btn("\u23ed")
        self.next_btn.clicked.connect(self.media.next_track)
        controls.addWidget(self.prev_btn)
        controls.addSpacing(14)
        controls.addWidget(self.play_btn)
        controls.addSpacing(14)
        controls.addWidget(self.next_btn)
        controls.addStretch(1)
        lay2.addLayout(controls)

    def _flat_btn(self, label):
        btn = QPushButton(label)
        btn.setFixedSize(38, 38)
        btn.setStyleSheet(
            "QPushButton { background:transparent; color:rgba(255,255,255,204);"
            "border:none; border-radius:19px; font-size:16px; }"
            "QPushButton:hover { background:rgba(255,255,255,26); color:#FFF; }")
        return btn

    def update_media(self, info):
        if info.get("title"):
            self.title.setText(info["title"])
            self.artist.setText(info.get("artist") or "")
            playing = bool(info.get("playing"))
            self.play_btn.setText("\u23f8" if playing else "\u25b6")
            self.cover.setText("\u266a" if playing else "\u23f8")
            self.status_lbl.setText("En lecture" if playing else "En pause")
        pos = info.get("position")
        dur = info.get("duration")
        if dur:
            self.progress.setValue(int(max(0.0, min(1.0, (pos or 0) / dur))
                                       * 1000))
            self.cur_lbl.setText(self._mmss(pos or 0))
            self.dur_lbl.setText(self._mmss(dur))

    @staticmethod
    def _mmss(seconds):
        seconds = int(seconds)
        return "{}:{:02d}".format(seconds // 60, seconds % 60)


# ============================================================
# ONGET 4 : BUDGET & ARGENT
# ============================================================
class BalanceChart(QWidget):
    """Courbe du solde : segments verts (ajout), rouges (depense)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._points = []

    def set_points(self, points):
        self._points = points
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        if len(self._points) < 2:
            p.setPen(QColor("#8E8E93"))
            p.drawText(self.rect(), Qt.AlignCenter,
                       "Definis un budget ou ajoute une entree")
            p.end()
            return
        balances = [b for _, b, _ in self._points]
        top = max(max(balances), self._points[0][2] or 1) * 1.1 or 1
        n = len(self._points)
        step = w / (n - 1) if n > 1 else w
        ys = [h - 6 - (b / top) * (h - 14) for _, b, _ in self._points]
        for i in range(len(ys) - 1):
            color = QColor("#38E8B0") if ys[i + 1] <= ys[i] else QColor(RED)
            p.setPen(QPen(color, 2.0))
            p.drawLine(int(i * step), int(ys[i]),
                       int((i + 1) * step), int(ys[i + 1]))
        if self._points[0][2]:
            budget_y = int(h - (self._points[0][2] / top) * (h - 14) - 6)
            p.setPen(QColor("#3a3a40"))
            p.drawLine(0, budget_y, w, budget_y)
        p.end()


class BudgetTab(QWidget):
    def __init__(self, budget, parent=None):
        super().__init__(parent)
        self.budget = budget
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        # ---- gauche (5/12) : saisie ----
        left, left_lay = _card()
        head = QHBoxLayout()
        t = QLabel("Suivi Budget du Jour")
        t.setStyleSheet("font-size:12px; font-weight:600;")
        head.addWidget(t)
        head.addStretch(1)
        reset = QPushButton("Reinitialiser")
        reset.setObjectName("LinkBtn")
        reset.setCursor(Qt.PointingHandCursor)
        reset.clicked.connect(self._reset)
        head.addWidget(reset)
        left_lay.addLayout(head)

        self.amount = QLineEdit()
        self.amount.setPlaceholderText("Budget initial (ex : 50000)")
        left_lay.addWidget(self.amount)
        self.add_btn = QPushButton("+ Budget")
        self.add_btn.setObjectName("Accent")
        self.add_btn.clicked.connect(self._add_budget)
        left_lay.addWidget(self.add_btn)

        self.exp_label = QLineEdit()
        self.exp_label.setPlaceholderText("Prix demande (ex : 12000)")
        left_lay.addWidget(self.exp_label)
        self.exp_add = QPushButton("- Prix")
        self.exp_add.setObjectName("Orange")
        self.exp_add.clicked.connect(self._add_expense)
        left_lay.addWidget(self.exp_add)

        left_lay.addStretch(1)
        left_lay.addWidget(_hline())
        hist_lbl = QLabel("Derniers mouvements :")
        hist_lbl.setObjectName("Muted")
        left_lay.addWidget(hist_lbl)
        self.history = QListWidget()
        self.history.setFixedHeight(64)
        left_lay.addWidget(self.history)
        lay.addWidget(left, 5)

        # ---- droite (7/12) : statistiques + courbe ----
        right, right_lay = _card()
        head2 = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(0)
        sub = QLabel("Solde restant aujourd'hui")
        sub.setObjectName("Muted")
        bal_row = QHBoxLayout()
        bal_row.setSpacing(8)
        self.balance_lbl = QLabel("--")
        self.balance_lbl.setObjectName("MonoBig")
        self.pct_badge = QLabel("--")
        self.pct_badge.setStyleSheet(
            "background:rgba(56,232,176,38); color:#38E8B0; font-size:11px;"
            "font-weight:600; padding:1px 6px; border-radius:6px;")
        bal_row.addWidget(self.balance_lbl)
        bal_row.addWidget(self.pct_badge)
        bal_row.addStretch(1)
        col.addWidget(sub)
        col.addLayout(bal_row)
        head2.addLayout(col, 1)
        side = QVBoxLayout()
        side.setSpacing(0)
        self.initial_lbl = QLabel("Initial : --")
        self.spent_lbl = QLabel("Depense : --")
        for lbl in (self.initial_lbl, self.spent_lbl):
            lbl.setObjectName("Muted")
            side.addWidget(lbl)
        self.spent_lbl.setStyleSheet("color:#FF6B2B;")
        head2.addLayout(side)
        right_lay.addLayout(head2)

        chart_box = QFrame()
        chart_box.setStyleSheet(
            "background:#0A0A0C; border:1px solid rgba(255,255,255,15);"
            "border-radius:12px;")
        chart_lay = QVBoxLayout(chart_box)
        chart_lay.setContentsMargins(6, 6, 6, 6)
        self.chart = BalanceChart()
        chart_lay.addWidget(self.chart)
        right_lay.addWidget(chart_box, 1)
        lay.addWidget(right, 7)

        self.budget.changed.connect(self.refresh)
        self.refresh()

    def _reset(self):
        self.budget.reset_day()

    def _parse(self, text):
        try:
            value = float(text.replace(",", ".").replace(" ", ""))
        except ValueError:
            return 0.0
        return value if value > 0 else 0.0

    def _add_budget(self):
        value = self._parse(self.amount.text())
        if value <= 0:
            return
        if self.budget.budget() == 0 and not any(
                tr["type"] == "in" for tr in self.budget.transactions()):
            self.budget.set_budget(value)
        else:
            self.budget.add_income(value)
        self.amount.clear()

    def _add_expense(self):
        value = self._parse(self.exp_label.text())
        if value <= 0:
            return
        self.budget.add_expense(value)
        self.exp_label.clear()

    def refresh(self):
        cur = self.budget.currency
        self.history.clear()
        for tr in self.budget.transactions():
            sign = "+" if tr["type"] == "in" else "-"
            QListWidgetItem("{} {} {:.0f} {}  ({})".format(
                tr["time"], sign, float(tr["amount"]), cur, tr["label"]),
                self.history)
        points = []
        solde = 0.0
        for tr in self.budget.transactions():
            solde += float(tr["amount"]) if tr["type"] == "in" \
                else -float(tr["amount"])
            points.append((tr["label"], solde, self.budget.budget()))
        self.chart.set_points(points)
        self.balance_lbl.setText("{:,.0f} {}".format(solde, cur)
                                 .replace(",", " "))
        pct = self.budget.remaining_pct()
        ok = solde >= 0
        self.balance_lbl.setStyleSheet(
            "font-size:19px; font-weight:700; color:{};"
            .format("#FFFFFF" if ok else "#FF6B2B"))
        self.pct_badge.setText("{:.0f} %".format(pct))
        self.pct_badge.setStyleSheet(
            "background:rgba(56,232,176,38); color:#38E8B0; font-size:11px;"
            "font-weight:600; padding:1px 6px; border-radius:6px;"
            if ok else
            "background:rgba(255,107,43,38); color:#FF6B2B; font-size:11px;"
            "font-weight:600; padding:1px 6px; border-radius:6px;")
        self.initial_lbl.setText("Initial : {:,.0f} {}".format(
            self.budget.budget(), cur).replace(",", " "))
        self.spent_lbl.setText("Depense : {:,.0f} {}".format(
            self.budget.spent(), cur).replace(",", " "))


# ============================================================
# ONGET 5 : ETAGERE A FICHIERS
# ============================================================
class ShelfList(QListWidget):
    """Liste qui accepte les depots ET permet de re-glisser un
    fichier vers une autre application."""

    def __init__(self, paths, parent=None):
        super().__init__(parent)
        self._paths = paths
        self.setAcceptDrops(True)
        self.setDragEnabled(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path and path not in self._paths:
                self._paths.append(path)
                QListWidgetItem(" " + os.path.basename(path), self)
        event.acceptProposedAction()

    def startDrag(self, actions):
        item = self.currentItem()
        index = self.currentRow()
        if item is None or not (0 <= index < len(self._paths)):
            return
        drag = QDrag(self)
        from PySide6.QtCore import QMimeData, QUrl
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(self._paths[index])])
        drag.setMimeData(mime)
        drag.exec(Qt.CopyAction)


class ShelfTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        card, card_lay = _card()
        card.setStyleSheet(
            "QFrame#Card { background:#141418; border:2px dashed"
            " rgba(255,255,255,38); border-radius:16px; }")

        head = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(0)
        t = QLabel("Etagere a fichiers temporaire")
        t.setStyleSheet("font-size:12px; font-weight:600;")
        hint = QLabel("Glissez-deposez vos fichiers ici")
        hint.setObjectName("Muted")
        col.addWidget(t)
        col.addWidget(hint)
        head.addLayout(col, 1)
        browse = QPushButton("+ Parcourir")
        browse.setObjectName("SoftBtn")
        browse.clicked.connect(self._browse)
        head.addWidget(browse)
        card_lay.addLayout(head)

        self._paths = []
        self.list = ShelfList(self._paths)
        self.list.itemDoubleClicked.connect(self._open)
        card_lay.addWidget(self.list, 1)

        foot = QHBoxLayout()
        foot_hint = QLabel("Acces rapide depuis n'importe quelle fenetre "
                           "Windows - double-clic = ouvrir, re-glisse vers une app")
        foot_hint.setObjectName("Muted")
        foot.addWidget(foot_hint, 1)
        clear = QPushButton("Vider l'etagere")
        clear.setObjectName("LinkBtn")
        clear.clicked.connect(self._clear)
        foot.addWidget(clear)
        card_lay.addLayout(foot)
        lay.addWidget(card)

    def _browse(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Choisir des fichiers")
        for f in files:
            if f not in self._paths:
                self._paths.append(f)
                QListWidgetItem(" " + os.path.basename(f), self.list)

    def _clear(self):
        self._paths.clear()
        self.list.clear()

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
# ONGET 6 : ASSISTANT VOCAL NOVA
# ============================================================
class VoiceTab(QWidget):
    listening_changed = Signal(bool)

    def __init__(self, budget, media, parent=None):
        super().__init__(parent)
        self.budget = budget
        self.media = media
        self._last_weather = None
        self._continuous = False
        self._worker = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        card, lay2 = _card()
        lay.addWidget(card)

        head = QHBoxLayout()
        dot = QLabel("\u25cf")
        dot.setStyleSheet("color:#38E8B0; font-size:10px;")
        self.status_lbl = QLabel("NOVA a l'ecoute (fr-FR)")
        self.status_lbl.setStyleSheet("font-size:12px; font-weight:600;")
        head.addWidget(dot)
        head.addWidget(self.status_lbl)
        head.addStretch(1)
        self.mic_btn = QPushButton("Micro Actif")
        self.mic_btn.setObjectName("MicPill")
        self.mic_btn.setCheckable(True)
        self.mic_btn.setCursor(Qt.PointingHandCursor)
        self.mic_btn.toggled.connect(self._toggle_mic)
        head.addWidget(self.mic_btn)
        lay2.addLayout(head)

        wave_box = QFrame()
        wave_box.setStyleSheet(
            "background:#0A0A0C; border:1px solid rgba(255,255,255,15);"
            "border-radius:12px;")
        wave_lay = QVBoxLayout(wave_box)
        wave_lay.setContentsMargins(8, 4, 8, 4)
        self.wave = WaveWidget()
        wave_lay.addWidget(self.wave)
        lay2.addWidget(wave_box, 1)

        transcript_box = QFrame()
        transcript_box.setStyleSheet(
            "background:#0A0A0C; border:1px solid rgba(255,255,255,15);"
            "border-radius:12px;")
        tb_lay = QHBoxLayout(transcript_box)
        tb_lay.setContentsMargins(10, 5, 10, 5)
        self.transcript_lbl = QLabel("\u00ab Parle ou clique sur une commande \u00bb")
        self.transcript_lbl.setStyleSheet("font-size:11px;")
        self.reply_lbl = QLabel("--")
        self.reply_lbl.setObjectName("AccentSmall")
        tb_lay.addWidget(self.transcript_lbl, 1)
        tb_lay.addWidget(self.reply_lbl)
        lay2.addWidget(transcript_box)

        chips = QHBoxLayout()
        chips.setSpacing(6)
        for label, cmd in (("\U0001f399 \u00ab Budget restant \u00bb", "budget"),
                           ("\U0001f399 \u00ab Etat du PC \u00bb", "pc"),
                           ("\U0001f399 \u00ab Pause musique \u00bb", "music"),
                           ("\U0001f399 \u00ab Meteo \u00bb", "meteo")):
            chip = QPushButton(label)
            chip.setObjectName("Chip")
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _=False, c=cmd: self._quick(c))
            chips.addWidget(chip)
        chips.addStretch(1)
        lay2.addLayout(chips)

    # ---------------- commandes ----------------
    def _quick(self, cmd):
        if cmd == "budget":
            self._run("quel est mon budget restant")
        elif cmd == "pc":
            self.transcript_lbl.setText("\u00ab Etat du PC \u00bb")
            self.reply_lbl.setText(self._pc_status())
        elif cmd == "music":
            self._run("mets pause")
        elif cmd == "meteo":
            self.transcript_lbl.setText("\u00ab Meteo \u00bb")
            w = self._last_weather
            if w:
                self.reply_lbl.setText("{} : {:.0f}\u00b0C, {}".format(
                    w.get("city", "--"), w.get("temp") or 0,
                    w.get("desc", "")))
            else:
                self.reply_lbl.setText("Meteo pas encore chargee")

    def _pc_status(self):
        try:
            import psutil
            cpu = psutil.cpu_percent(interval=None)
            vm = psutil.virtual_memory()
            return "CPU {:.0f} % - RAM {:.1f}/{:.0f} Go".format(
                cpu, vm.used / (1024 ** 3), vm.total / (1024 ** 3))
        except Exception:
            return "Stats indisponibles"

    def _run(self, text):
        self.transcript_lbl.setText("\u00ab {} \u00bb".format(text))
        self.reply_lbl.setText(handle_command(text, self.budget, self.media))

    def set_weather(self, data):
        self._last_weather = data

    def set_level(self, level):
        self.wave.set_level(level)

    # ---------------- micro ----------------
    def _toggle_mic(self, on):
        self._continuous = on
        self.mic_btn.setText("Micro Actif" if on else "Micro Coup\u00e9")
        if on and not (self._worker and self._worker.isRunning()):
            self._start_dictation()

    def _start_dictation(self):
        self.status_lbl.setText("Je t'ecoute... parle maintenant")
        self._worker = VoiceWorker()
        self._worker.transcript.connect(self._on_transcript)
        self._worker.failed.connect(self._on_fail)
        self._worker.finished.connect(self._on_done)
        self._worker.start()

    def _on_transcript(self, text):
        self._run(text)

    def _on_fail(self, message):
        self.status_lbl.setText(message)
        self._continuous = False
        self.mic_btn.setChecked(False)

    def _on_done(self):
        if self._continuous:
            QTimer.singleShot(600, self._start_dictation)
        else:
            self.status_lbl.setText("NOVA a l'ecoute (fr-FR)")


# ============================================================
# CONTENEUR PRINCIPAL DU TIROIR
# ============================================================
class Drawer(QWidget):
    pin_changed = Signal(bool)
    settings_requested = Signal()
    closed = Signal()

    def __init__(self, budget, media, parent=None):
        super().__init__(parent)
        self.setFixedSize(700, 348)
        self.setObjectName("Drawer")

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 8)
        root.setSpacing(4)

        # ---------- en-tete ----------
        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(NovaBadge())
        self.tab_title = QLabel("Home")
        self.tab_title.setObjectName("HeaderTitle")
        header.addWidget(self.tab_title)
        header.addWidget(_sep_label())
        self.tab_subtitle = QLabel("Heure locale & Meteo")
        self.tab_subtitle.setObjectName("Muted")
        header.addWidget(self.tab_subtitle)
        header.addStretch(1)

        self.game_badge = QLabel("Zero Lag Actif")
        self.game_badge.setStyleSheet(
            "background:rgba(56,232,176,38); color:#38E8B0; font-size:10px;"
            "font-weight:600; padding:1px 8px; border-radius:9px;"
            "border:1px solid rgba(56,232,176,77);")
        self.game_badge.hide()
        header.addWidget(self.game_badge)

        self.battery_lbl = QLabel("--%")
        self.battery_lbl.setObjectName("BatteryGreen")
        self.battery_icon = BatteryIcon()
        header.addWidget(self.battery_lbl)
        header.addWidget(self.battery_icon)
        header.addWidget(_sep_label())

        self.pin_btn = QPushButton("\U0001f4cc")
        self.pin_btn.setObjectName("IconBtn")
        self.pin_btn.setCheckable(True)
        self.pin_btn.setFixedSize(28, 24)
        self.pin_btn.setToolTip("Epingler l'encoche")
        self.pin_btn.toggled.connect(
            lambda checked: self.pin_changed.emit(checked))
        header.addWidget(self.pin_btn)
        self.close_btn = QPushButton("\u2715")
        self.close_btn.setObjectName("IconBtn")
        self.close_btn.setFixedSize(28, 24)
        self.close_btn.setToolTip("Reduire en encoche (Ctrl+Espace)")
        self.close_btn.clicked.connect(self.closed.emit)
        header.addWidget(self.close_btn)
        root.addLayout(header)
        root.addWidget(_hline())

        # ---------- onglets ----------
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.home_tab = HomeTab()
        self.perf_tab = PerfTab()
        self.media_tab = MediaTab(media)
        self.budget_tab = BudgetTab(budget)
        self.shelf_tab = ShelfTab()
        self.voice_tab = VoiceTab(budget, media)
        for tab in (self.home_tab, self.perf_tab, self.media_tab,
                    self.budget_tab, self.shelf_tab, self.voice_tab):
            self.stack.addWidget(tab)
        self.perf_tab.game_toggle.toggled.connect(
            self.game_badge.setVisible)

        # ---------- dock (pilule d'icones rondes) ----------
        dock_row = QHBoxLayout()
        dock_row.addStretch(1)
        dock_pill = QFrame()
        dock_pill.setObjectName("DockPill")
        dock_lay = QHBoxLayout(dock_pill)
        dock_lay.setContentsMargins(10, 5, 10, 5)
        dock_lay.setSpacing(12)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._dock_btns = {}
        for index, (key, name, subtitle, icon) in enumerate(TABS):
            btn = QPushButton(icon)
            btn.setObjectName("DockBtn")
            btn.setFixedSize(34, 34)
            btn.setToolTip("{} - {}".format(name, subtitle))
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=index, n=name, s=subtitle:
                                self._select_tab(i, n, s))
            self._group.addButton(btn, index)
            self._dock_btns[key] = btn
            dock_lay.addWidget(btn)
        dock_row.addWidget(dock_pill)
        dock_row.addStretch(1)
        root.addLayout(dock_row)
        self._dock_btns["home"].setChecked(True)

    def _select_tab(self, index, name, subtitle=None):
        self.stack.setCurrentIndex(index)
        self.tab_title.setText(name)
        if subtitle:
            self.tab_subtitle.setText(subtitle)
        else:
            for key, tab_name, tab_sub, _icon in TABS:
                if tab_name == name:
                    self.tab_subtitle.setText(tab_sub)
                    break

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
