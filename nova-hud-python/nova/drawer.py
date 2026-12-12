# ============================================================
# NOVA HUD - drawer.py
# Tiroir deploye 720x340 :
# - En-tete : badge NOVA (yeux) + titre d'onglet + sous-titre |
#   batterie, epingler, parametres, fermer
# - Zone centrale : 6 onglets (grilles bento, cartes #141418)
# - Dock bas : pilule sombre, icone active = cercle blanc 38px
# ============================================================
import datetime
import os
import subprocess
import sys

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QDrag, QLinearGradient, QPainter,
                           QPainterPath, QPen)
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
    QProgressBar, QPushButton, QSlider, QStackedWidget, QVBoxLayout, QWidget,
)

from nova.budget_manager import BudgetManager
from nova.eyes_widget import EyesWidget
from nova.theme import ACCENT, ORANGE, RED
from nova.voice import WaveWidget, handle_command, VoiceWorker
from nova.win_tools import boost_ram, media_key

# (cle, titre, sous-titre, icone)
TABS = [
    ("home",   "Home & Meteo",  "Horloge et meteo du jour",  "\u2302"),
    ("perf",   "Performance PC", "CPU, RAM, disque, Mode Jeu", "\u25a4"),
    ("media",  "Multimedia",    "Lecteur Windows en cours",  "\u266b"),
    ("budget", "Budget",        "Suivi du jour",             "\u25b2"),
    ("shelf",  "Etagere",       "Fichiers sous la main",     "\u25a3"),
    ("voice",  "NOVA Voix",     "Commandes vocales",         "\u25c9"),
]


class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")


def _card(title):
    card = Card()
    lay = QVBoxLayout(card)
    lay.setContentsMargins(12, 8, 12, 8)
    lay.setSpacing(3)
    head = QLabel(title)
    head.setObjectName("ToolTitle")
    lay.addWidget(head)
    return card, lay


def _toggle(label):
    btn = QPushButton(label)
    btn.setObjectName("Toggle")
    btn.setCheckable(True)
    return btn


# ============================================================
# ONGET 1 : HOME & METEO (2 cartes cote a cote)
# ============================================================
class HomeTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(10)

        # ---- carte horloge ----
        clock_card, clock_lay = _card("HORLOGE")
        self.clock = QLabel("--:--:--")
        self.clock.setObjectName("BigClock")
        clock_lay.addWidget(self.clock)
        self.date_lbl = QLabel("")
        self.date_lbl.setObjectName("Muted")
        clock_lay.addWidget(self.date_lbl)
        opts = QHBoxLayout()
        opts.setSpacing(6)
        self.format_box = QComboBox()
        self.format_box.addItems(["24 h", "12 h"])
        opts.addWidget(self.format_box)
        self.seconds_toggle = _toggle("Afficher secondes")
        self.seconds_toggle.setChecked(True)
        opts.addWidget(self.seconds_toggle)
        opts.addStretch(1)
        clock_lay.addLayout(opts)
        clock_lay.addStretch(1)
        lay.addWidget(clock_card, 1)

        # ---- carte meteo ----
        weather_card, weather_lay = _card("METEO LOCALE")
        wrow = QHBoxLayout()
        wrow.setSpacing(8)
        self.w_icon = QLabel("\U0001f321")
        self.w_icon.setStyleSheet("font-size:32px; background:transparent;")
        self.w_temp = QLabel("--")
        self.w_temp.setStyleSheet("font-size:26px; font-weight:700;")
        wrow.addWidget(self.w_icon)
        wrow.addWidget(self.w_temp)
        wcol = QVBoxLayout()
        wcol.setSpacing(0)
        self.w_desc = QLabel("Meteo : chargement...")
        self.w_desc.setObjectName("Muted")
        self.w_minmax = QLabel("Min / Max : --")
        self.w_minmax.setObjectName("Muted")
        self.w_extra = QLabel("Humidite : --  -  Vent : --")
        self.w_extra.setObjectName("Muted")
        wcol.addWidget(self.w_desc)
        wcol.addWidget(self.w_minmax)
        wcol.addWidget(self.w_extra)
        wrow.addLayout(wcol, 1)
        weather_lay.addLayout(wrow)
        weather_lay.addStretch(1)
        lay.addWidget(weather_card, 1)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    def _tick(self):
        now = datetime.datetime.now()
        days = ["lundi", "mardi", "mercredi", "jeudi", "vendredi",
                "samedi", "dimanche"]
        self.date_lbl.setText(days[now.weekday()].capitalize() + " " +
                              now.strftime("%d/%m/%Y"))
        if self.seconds_toggle.isChecked():
            fmt = "%H:%M:%S" if self.format_box.currentIndex() == 0 \
                else "%I:%M:%S %p"
        else:
            fmt = "%H:%M" if self.format_box.currentIndex() == 0 else "%I:%M %p"
        self.clock.setText(now.strftime(fmt))

    def update_weather(self, data):
        self.w_icon.setText(data.get("icon") or "\U0001f321")
        self.w_temp.setText("{:.0f}\u00b0".format(data.get("temp") or 0))
        self.w_desc.setText("{} - {}".format(data.get("city", ""),
                                             data.get("desc", "")))
        self.w_minmax.setText("Min / Max : {}\u00b0 / {}\u00b0".format(
            data.get("tmin") if data.get("tmin") is not None else "--",
            data.get("tmax") if data.get("tmax") is not None else "--"))
        self.w_extra.setText("Humidite : {} %  -  Vent : {} km/h".format(
            data.get("humidity") if data.get("humidity") is not None else "--",
            data.get("wind") if data.get("wind") is not None else "--"))

    def weather_failed(self, message):
        self.w_desc.setText(message)


# ============================================================
# ONGET 2 : PERFORMANCE PC (3 jauges + Mode Jeu)
# ============================================================
class PerfTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.game_mode = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(4)

        card, grid_lay = _card("PERFORMANCE PC")
        grid = QGridLayout()
        grid.setSpacing(6)
        self.bars = {}
        self.lbls = {}
        colors = {"CPU": "#38E8B0", "RAM": "#38b8e8", "GPU / Disque": "#FF6B2B"}
        for i, key in enumerate(("CPU", "RAM", "GPU / Disque")):
            lbl = QLabel(key)
            lbl.setObjectName("Muted")
            lbl.setFixedWidth(90)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setStyleSheet(
                "QProgressBar::chunk {{ background: {}; }}".format(colors[key]))
            grid.addWidget(lbl, i, 0)
            grid.addWidget(bar, i, 1)
            self.bars[key] = bar
            self.lbls[key] = lbl
        grid.setColumnStretch(1, 1)
        grid_lay.addLayout(grid)

        self.detail_lbl = QLabel("--")
        self.detail_lbl.setObjectName("Muted")
        grid_lay.addWidget(self.detail_lbl)

        charts = QHBoxLayout()
        from nova.widgets_extra import Sparkline
        self.cpu_chart = Sparkline(maximum=60)
        self.ram_chart = Sparkline(maximum=60)
        charts.addWidget(self.cpu_chart, 1)
        charts.addWidget(self.ram_chart, 1)
        grid_lay.addLayout(charts, 1)

        row = QHBoxLayout()
        self.mode_lbl = QLabel("Mode : Normal")
        self.mode_lbl.setObjectName("Muted")
        self.game_toggle = _toggle("Mode Jeu (Zero Lag)")
        self.game_toggle.toggled.connect(self._set_game_mode)
        row.addWidget(self.mode_lbl)
        row.addWidget(self.game_toggle, 1)
        row.addWidget(self._boost_btn())
        grid_lay.addLayout(row)
        lay.addWidget(card)

    def _boost_btn(self):
        self.boost_btn = QPushButton("Liberer la memoire")
        self.boost_btn.setObjectName("Orange")
        self.boost_btn.clicked.connect(self._boost)
        return self.boost_btn

    def _set_game_mode(self, on):
        self.game_mode = on
        self.mode_lbl.setText("Mode Jeu : animations en pause"
                              if on else "Mode : Normal")

    def update_stats(self, data):
        cpu = data.get("cpu") or 0
        ram = data.get("ram_gb")
        total = data.get("ram_total_gb")
        self.bars["CPU"].setValue(int(cpu))
        if ram is not None and total:
            self.bars["RAM"].setValue(int(ram / total * 100))
        disk = data.get("disk")
        if disk is not None:
            self.bars["GPU / Disque"].setValue(int(disk))
        details = []
        freq = data.get("freq_ghz")
        if freq:
            details.append("CPU {:.1f} GHz".format(freq))
        if ram is not None and total:
            details.append("RAM {:.1f} / {:.0f} Go".format(ram, total))
        if disk is not None:
            details.append("Disque {:.0f} %".format(disk))
        temp = data.get("temp")
        details.append("Temp : {:.0f}\u00b0C".format(temp) if temp is not None
                       else "Temp : non accessible")
        self.detail_lbl.setText("   -   ".join(details))
        if not self.game_mode:
            self.cpu_chart.add(cpu)
            self.ram_chart.add(self.bars["RAM"].value())

    def _boost(self):
        freed = boost_ram()
        self.mode_lbl.setText("Mode Jeu : memoire liberee ({} processus)"
                              .format(freed))


# ============================================================
# ONGET 3 : LECTEUR MULTIMEDIA (SMTC Windows)
# ============================================================
class MediaTab(QWidget):
    def __init__(self, media, parent=None):
        super().__init__(parent)
        self.media = media
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(12)

        self.cover = QLabel("\u266a")
        self.cover.setFixedSize(110, 110)
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setStyleSheet(
            "background:#0A0A0C; border:1px solid #242429; border-radius:12px;"
            "font-size:44px; color:#38E8B0;")
        lay.addWidget(self.cover)

        right = QVBoxLayout()
        right.setSpacing(3)
        self.title = QLabel("Aucune lecture detectee")
        self.title.setStyleSheet("font-size:15px; font-weight:700;")
        self.artist = QLabel("Lance Spotify, VLC... le titre s'affiche")
        self.artist.setObjectName("Muted")
        self.artist.setWordWrap(True)
        right.addWidget(self.title)
        right.addWidget(self.artist)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        self.progress.setFixedHeight(8)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet(
            "QProgressBar { background:#242429; border:none; border-radius:4px; }"
            "QProgressBar::chunk { background:#38E8B0; border-radius:4px; }")
        self.time_lbl = QLabel("--:-- / --:--")
        self.time_lbl.setObjectName("Muted")
        right.addWidget(self.progress)
        right.addWidget(self.time_lbl)

        btns = QHBoxLayout()
        btns.setSpacing(10)
        self.prev_btn = self._round_btn("\u23ee")
        self.prev_btn.clicked.connect(lambda: self._control("prev"))
        self.play_btn = QPushButton("\u25b6")
        self.play_btn.setObjectName("PlayBtn")
        self.play_btn.setFixedSize(48, 48)
        self.play_btn.clicked.connect(lambda: self._control("play"))
        self.next_btn = self._round_btn("\u23ed")
        self.next_btn.clicked.connect(lambda: self._control("next"))
        btns.addWidget(self.prev_btn)
        btns.addWidget(self.play_btn)
        btns.addWidget(self.next_btn)
        btns.addStretch(1)

        self.volume = QSlider(Qt.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(50)
        self.volume.setFixedWidth(150)
        self.volume.valueChanged.connect(self._on_volume)
        btns.addWidget(QLabel("\U0001f50a"))
        btns.addWidget(self.volume)
        mute_btn = self._round_btn("\U0001f507")
        mute_btn.clicked.connect(lambda: self._control("mute"))
        btns.addWidget(mute_btn)
        right.addLayout(btns)
        right.addStretch(1)
        lay.addLayout(right, 1)

    def _round_btn(self, label):
        btn = QPushButton(label)
        btn.setFixedSize(40, 40)
        btn.setStyleSheet(
            "QPushButton { background:#141418; color:#8E8E93;"
            "border:1px solid #242429; border-radius:20px; font-size:15px; }"
            "QPushButton:hover { color:#FFFFFF; border-color:#38E8B0; }")
        return btn

    def update_media(self, info):
        if info.get("title"):
            self.title.setText(info["title"])
            self.artist.setText(info.get("artist") or "")
            self.play_btn.setText("\u23f8" if info.get("playing") else "\u25b6")
            self.cover.setText("\u266a" if info.get("playing") else "\u23f8")
        pos = info.get("position")
        dur = info.get("duration")
        if dur:
            self.progress.setValue(int(max(0.0, min(1.0, (pos or 0) / dur))
                                       * 1000))
            self.time_lbl.setText("{} / {}".format(self._mmss(pos or 0),
                                                   self._mmss(dur)))

    @staticmethod
    def _mmss(seconds):
        seconds = int(seconds)
        return "{}:{:02d}".format(seconds // 60, seconds % 60)

    def _control(self, key):
        if key == "play":
            self.media.toggle_play()
        elif key == "next":
            self.media.next_track()
        elif key == "prev":
            self.media.prev_track()
        elif key == "mute":
            self.media.mute()

    def _on_volume(self, value):
        old = getattr(self, "_last_vol", 50)
        steps = int(abs(value - old) / 2)
        if steps:
            if value > old:
                self.media.volume_up(steps)
            else:
                self.media.volume_down(steps)
        self._last_vol = value


# ============================================================
# ONGET 4 : BUDGET & ARGENT (saisie gauche / stats droite)
# ============================================================
class BalanceChart(QWidget):
    """Courbe du solde : segments verts (ajout), rouges (depense)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(80)
        self._points = []   # [(label, solde, budget)]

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
        # remplissage doux sous la courbe
        path = QPainterPath()
        for i, y in enumerate(ys):
            if i == 0:
                path.moveTo(0, y)
            else:
                path.lineTo(i * step, y)
        fill = QPainterPath(path)
        fill.lineTo(w, h)
        fill.lineTo(0, h)
        fill.closeSubpath()
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor(56, 232, 176, 60))
        grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawPath(fill)
        # segments colorés : vert si le solde monte, rouge s'il descend
        for i in range(len(ys) - 1):
            color = ACCENT if ys[i + 1] <= ys[i] else RED
            p.setPen(QPen(QColor(color), 2.0))
            p.drawLine(QRectF(i * step, ys[i], 0, 0).topLeft(),
                       QPointF_line(i + 1, step, ys))
        # ligne du budget initial
        if self._points[0][2]:
            budget_y = h - (self._points[0][2] / top) * (h - 14) - 6
            p.setPen(QColor("#3a3a40"))
            p.drawLine(0, int(budget_y), w, int(budget_y))
        p.end()


def QPointF_line(i, step, ys):
    from PySide6.QtCore import QPointF
    return QPointF(i * step, ys[i])


class BudgetTab(QWidget):
    def __init__(self, budget, parent=None):
        super().__init__(parent)
        self.budget = budget
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(10)

        # ---- panneau gauche : saisie rapide ----
        left, left_lay = _card("SAISIE RAPIDE")
        self.amount = QDoubleSpinBox()
        self.amount.setRange(0, 100000000)
        self.amount.setDecimals(0)
        self.amount.setPrefix("+ ")
        self.amount.setSuffix(" " + self.budget.currency)
        left_lay.addWidget(self.amount)
        self.validate = QPushButton("Budget du jour / Entree")
        self.validate.setObjectName("Orange")
        self.validate.clicked.connect(self._on_validate)
        left_lay.addWidget(self.validate)

        self.exp_label = QLineEdit()
        self.exp_label.setPlaceholderText("Prix demande / depense (ex : taxi)")
        left_lay.addWidget(self.exp_label)
        self.exp_amount = QDoubleSpinBox()
        self.exp_amount.setRange(0, 100000000)
        self.exp_amount.setDecimals(0)
        self.exp_amount.setPrefix("- ")
        self.exp_amount.setSuffix(" " + self.budget.currency)
        left_lay.addWidget(self.exp_amount)
        self.exp_add = QPushButton("Ajouter depense")
        self.exp_add.setObjectName("Orange")
        self.exp_add.clicked.connect(self._on_expense)
        left_lay.addWidget(self.exp_add)
        left_lay.addStretch(1)
        lay.addWidget(left, 1)

        # ---- panneau droit : statistiques dynamiques ----
        right, right_lay = _card("STATISTIQUES DU JOUR")
        self.balance_lbl = QLabel("Solde : --")
        self.balance_lbl.setStyleSheet(
            "font-size:22px; font-weight:700; color:#38E8B0;")
        self.variation_lbl = QLabel("--")
        self.variation_lbl.setObjectName("Muted")
        right_lay.addWidget(self.balance_lbl)
        right_lay.addWidget(self.variation_lbl)
        self.chart = BalanceChart()
        right_lay.addWidget(self.chart, 1)
        self.spent_lbl = QLabel("Depense aujourd'hui : --")
        self.spent_lbl.setObjectName("Muted")
        right_lay.addWidget(self.spent_lbl)
        self.history = QListWidget()
        self.history.setFixedHeight(74)
        right_lay.addWidget(self.history)
        lay.addWidget(right, 1)

        self.budget.changed.connect(self.refresh)
        self.refresh()

    def _on_validate(self):
        value = float(self.amount.value())
        if value <= 0:
            return
        if self.budget.budget() == 0 and not any(
                tr["type"] == "in" for tr in self.budget.transactions()):
            self.budget.set_budget(value)
        else:
            self.budget.add_income(value)
        self.amount.setValue(0)

    def _on_expense(self):
        value = float(self.exp_amount.value())
        if value <= 0:
            return
        self.budget.add_expense(value, self.exp_label.text().strip() or "Depense")
        self.exp_label.clear()
        self.exp_amount.setValue(0)

    def refresh(self):
        cur = self.budget.currency
        self.amount.setSuffix(" " + cur)
        self.exp_amount.setSuffix(" " + cur)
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
        pct = self.budget.remaining_pct()
        ok = solde >= 0
        self.balance_lbl.setText("Solde : {:.0f} {} ({:.0f} %)"
                                 .format(solde, cur, pct))
        self.balance_lbl.setStyleSheet(
            "font-size:22px; font-weight:700; color:{};".format(
                "#38E8B0" if ok else "#FF6B2B"))
        if self.budget.budget() > 0:
            var = (solde - self.budget.budget()) / self.budget.budget() * 100
            color = "#38E8B0" if var >= 0 else "#FF453A"
            self.variation_lbl.setStyleSheet("color:{}; font-weight:700;"
                                             .format(color))
            self.variation_lbl.setText("{} {:.1f} % depuis le debut du jour"
                                       .format("+" if var >= 0 else "", var))
        else:
            self.variation_lbl.setText("Definis un budget pour commencer")
        self.spent_lbl.setText("Depense aujourd'hui : {:.0f} {}"
                               .format(self.budget.spent(), cur))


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
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(4)
        card, card_lay = _card("ETAGERE")
        hint = QLabel("Glisse des fichiers ici depuis l'explorateur. "
                      "1 clic = selection, double-clic = ouvrir ; "
                      "re-glisse-les vers une autre app.")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        card_lay.addWidget(hint)
        row = QHBoxLayout()
        self._paths = []
        self.list = ShelfList(self._paths)
        self.list.itemDoubleClicked.connect(self._open)
        row.addWidget(self.list, 1)
        btns = QVBoxLayout()
        add = QPushButton("Parcourir...")
        add.clicked.connect(self._browse)
        clear = QPushButton("Vider")
        clear.clicked.connect(self._clear)
        btns.addWidget(add)
        btns.addWidget(clear)
        btns.addStretch(1)
        row.addLayout(btns)
        card_lay.addLayout(row, 1)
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
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(4)

        card, card_lay = _card("ASSISTANT VOCAL")
        self.wave = WaveWidget()
        card_lay.addWidget(self.wave, 1)

        self.live = QLabel("Clique Micro et parle, ou tape une commande "
                           "(essai : quel est mon budget restant ? / mets pause)")
        self.live.setObjectName("Muted")
        self.live.setWordWrap(True)
        card_lay.addWidget(self.live)

        shortcuts = QHBoxLayout()
        shortcuts.setSpacing(6)
        for text in ("Ouvre Chrome", "Solde budget", "Pause musique"):
            btn = QPushButton(text)
            btn.setObjectName("Accent")
            btn.clicked.connect(lambda _=False, t=text: self._shortcut(t))
            shortcuts.addWidget(btn)
        shortcuts.addStretch(1)
        card_lay.addLayout(shortcuts)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.input = QLineEdit()
        self.input.setPlaceholderText("ouvre chrome, mets pause, budget...")
        self.input.returnPressed.connect(self._on_typed)
        self.mic_btn = QPushButton("Micro")
        self.mic_btn.setObjectName("Accent")
        self.mic_btn.clicked.connect(self._on_mic)
        row.addWidget(self.input, 1)
        row.addWidget(self.mic_btn)
        card_lay.addLayout(row)
        lay.addWidget(card)

        self._worker = None

    def _shortcut(self, text):
        commands = {"Ouvre Chrome": "ouvre chrome",
                    "Solde budget": "quel est mon budget restant",
                    "Pause musique": "mets pause"}
        self.live.setText(handle_command(commands[text], self.budget,
                                         self.media))

    def set_level(self, level):
        self.wave.set_level(level)

    def _on_typed(self):
        self.live.setText(handle_command(self.input.text(),
                                         self.budget, self.media))
        self.input.clear()

    def _on_mic(self):
        if self._worker and self._worker.isRunning():
            return
        self.mic_btn.setEnabled(False)
        self.listening_changed.emit(True)
        self.live.setText("Ecoute... parle maintenant")
        self._worker = VoiceWorker()
        self._worker.transcript.connect(self._on_transcript)
        self._worker.failed.connect(self._on_fail)
        self._worker.finished.connect(self._on_done)
        self._worker.start()

    def _on_transcript(self, text):
        self.live.setText(handle_command(text, self.budget, self.media))

    def _on_fail(self, message):
        self.live.setText(message)

    def _on_done(self):
        self.mic_btn.setEnabled(True)
        self.listening_changed.emit(False)


# ============================================================
# CONTENEUR PRINCIPAL DU TIROIR
# ============================================================
class Drawer(QWidget):
    pin_changed = Signal(bool)
    settings_requested = Signal()
    closed = Signal()

    def __init__(self, budget, media, parent=None):
        super().__init__(parent)
        self.setFixedSize(720, 340)
        self.setObjectName("Drawer")

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(5)

        # ---------- en-tete ----------
        header = QHBoxLayout()
        header.setSpacing(8)
        self.head_eyes = EyesWidget(38, 12)
        header.addWidget(self.head_eyes)
        badge = QLabel("NOVA")
        badge.setStyleSheet("color:#38E8B0; font-weight:800; font-size:12px;")
        header.addWidget(badge)
        self.tab_title = QLabel("Home & Meteo")
        self.tab_title.setObjectName("HeaderTitle")
        header.addWidget(self.tab_title)
        sep = QLabel("|")
        sep.setStyleSheet("color:#242429; font-weight:700;")
        header.addWidget(sep)
        self.tab_subtitle = QLabel("Horloge et meteo du jour")
        self.tab_subtitle.setObjectName("Muted")
        header.addWidget(self.tab_subtitle)
        header.addStretch(1)
        self.battery_lbl = QLabel("")
        self.battery_lbl.setObjectName("BatteryGreen")
        header.addWidget(self.battery_lbl)
        self.pin_btn = QPushButton("Epingler")
        self.pin_btn.setObjectName("Pin")
        self.pin_btn.setCheckable(True)
        self.pin_btn.setToolTip("Garder le tiroir ouvert")
        self.pin_btn.toggled.connect(
            lambda checked: self.pin_changed.emit(checked))
        header.addWidget(self.pin_btn)
        self.settings_btn = QPushButton("Parametres")
        self.settings_btn.clicked.connect(self.settings_requested.emit)
        header.addWidget(self.settings_btn)
        self.close_btn = QPushButton("x")
        self.close_btn.setFixedWidth(28)
        self.close_btn.clicked.connect(self.closed.emit)
        header.addWidget(self.close_btn)
        root.addLayout(header)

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

        # ---------- dock (pilule d'icones) ----------
        dock_pill = QFrame()
        dock_pill.setObjectName("DockPill")
        dock_pill.setFixedHeight(48)
        dock = QHBoxLayout(dock_pill)
        dock.setContentsMargins(14, 4, 14, 4)
        dock.setSpacing(10)
        dock.addStretch(1)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._dock_btns = {}
        for index, (key, name, subtitle, icon) in enumerate(TABS):
            btn = QPushButton(icon)
            btn.setObjectName("DockBtn")
            btn.setFixedSize(38, 38)
            btn.setToolTip("{} - {}".format(name, subtitle))
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=index, n=name, s=subtitle:
                                self._select_tab(i, n, s))
            self._group.addButton(btn, index)
            self._dock_btns[key] = btn
            dock.addWidget(btn)
        dock.addStretch(1)
        root.addWidget(dock_pill)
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
