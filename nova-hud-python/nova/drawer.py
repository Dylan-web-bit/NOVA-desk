# ============================================================
# NOVA HUD - drawer.py
# Tiroir deploye 680x310 :
# - En-tete : yeux NOVA + titre d'onglet | batterie, epingler,
#   parametres, fermer
# - Zone centrale : 6 cartes modulaires (onglets)
# - Dock bas : pilule sombre, icone active = cercle blanc plein
# ============================================================
import datetime
import os
import subprocess
import sys

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QDrag
from PySide6.QtWidgets import (
    QButtonGroup, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
    QProgressBar, QPushButton, QSlider, QStackedWidget, QVBoxLayout, QWidget,
)

from nova.budget_manager import BudgetManager
from nova.eyes_widget import EyesWidget
from nova.theme import ACCENT, ORANGE
from nova.voice import WaveWidget, handle_command, VoiceWorker
from nova.win_tools import boost_ram, media_key

TABS = [
    ("home",   "Home & Meteo",   "\u2302"),   # maison
    ("perf",   "Performance PC", "\u25a4"),   # puce/CPU
    ("media",  "Multimedia",     "\u266b"),   # note de musique
    ("budget", "Budget",         "\u25b2"),   # graphique/bourse
    ("shelf",  "Etagere",        "\u25a3"),   # dossier
    ("voice",  "NOVA Voix",      "\u25c9"),   # micro/onde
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


# ============================================================
# ONGET 1 : HOME & METEO
# ============================================================
class HomeTab(Card):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)

        self.clock = QLabel("--:--")
        self.clock.setObjectName("BigClock")
        self.date_lbl = QLabel("")
        self.date_lbl.setObjectName("Muted")
        lay.addWidget(self.clock)
        lay.addWidget(self.date_lbl)

        weather_row = QHBoxLayout()
        weather_row.setSpacing(8)
        self.w_icon = QLabel("🌡")
        self.w_icon.setStyleSheet("font-size:30px; background:transparent;")
        self.w_temp = QLabel("--")
        self.w_temp.setStyleSheet("font-size:24px; font-weight:700;")
        wcol = QVBoxLayout()
        wcol.setSpacing(0)
        self.w_desc = QLabel("Meteo : chargement...")
        self.w_desc.setObjectName("Muted")
        self.w_minmax = QLabel("Min / Max : --")
        self.w_minmax.setObjectName("Muted")
        wcol.addWidget(self.w_desc)
        wcol.addWidget(self.w_minmax)
        weather_row.addWidget(self.w_icon)
        weather_row.addWidget(self.w_temp)
        weather_row.addLayout(wcol, 1)
        lay.addLayout(weather_row)

        self.sys_lbl = QLabel("Systeme : chargement...")
        self.sys_lbl.setObjectName("Muted")
        self.bat_lbl = QLabel("Batterie : --")
        self.bat_lbl.setObjectName("Muted")
        lay.addWidget(self.sys_lbl)
        lay.addWidget(self.bat_lbl)
        lay.addStretch(1)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    def _tick(self):
        now = datetime.datetime.now()
        self.clock.setText(now.strftime("%H:%M"))
        days = ["lundi", "mardi", "mercredi", "jeudi", "vendredi",
                "samedi", "dimanche"]
        self.date_lbl.setText(days[now.weekday()].capitalize() +
                              " " + now.strftime("%d/%m/%Y"))

    def update_weather(self, data):
        self.w_icon.setText(data.get("icon") or "🌡")
        self.w_temp.setText("{:.0f}°".format(data.get("temp") or 0))
        self.w_desc.setText("{} - {}".format(data.get("city", ""),
                                             data.get("desc", "")))
        self.w_minmax.setText("Min / Max : {}° / {}°".format(
            data.get("tmin") if data.get("tmin") is not None else "--",
            data.get("tmax") if data.get("tmax") is not None else "--"))

    def weather_failed(self, message):
        self.w_desc.setText(message)

    def update_stats(self, data):
        cpu, ram = data.get("cpu"), data.get("ram_gb")
        total = data.get("ram_total_gb")
        ram_txt = ("RAM {:.1f} / {:.0f} Go".format(ram, total)
                   if ram is not None and total else "RAM --")
        self.sys_lbl.setText("CPU {:.0f} % - {}".format(cpu or 0, ram_txt))
        bat = data.get("battery")
        if bat is None:
            self.bat_lbl.setText("PC fixe (sur secteur)")
        else:
            src = "sur secteur" if data.get("plugged") else "sur batterie"
            self.bat_lbl.setText("Batterie {:.0f} % ({})".format(bat, src))


# ============================================================
# ONGET 2 : PERFORMANCE PC
# ============================================================
class PerfTab(Card):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)

        grid = QGridLayout()
        grid.setSpacing(8)
        self.bars = {}
        self.lbls = {}
        for i, key in enumerate(("CPU", "RAM", "Disque", "Temperature")):
            lbl = QLabel(key)
            lbl.setObjectName("Muted")
            bar = QProgressBar()
            bar.setRange(0, 100)
            grid.addWidget(lbl, i % 2, (i // 2) * 2)
            grid.addWidget(bar, i % 2, (i // 2) * 2 + 1)
            self.bars[key] = bar
            self.lbls[key] = lbl
        lay.addLayout(grid)

        from nova.widgets_extra import Sparkline
        charts = QHBoxLayout()
        self.cpu_chart = Sparkline(maximum=60)
        self.ram_chart = Sparkline(maximum=60)
        charts.addWidget(self.cpu_chart, 1)
        charts.addWidget(self.ram_chart, 1)
        lay.addLayout(charts, 1)

        row = QHBoxLayout()
        self.mode_lbl = QLabel("Mode : Normal")
        self.mode_lbl.setObjectName("Muted")
        self.boost_btn = QPushButton("Jeu / Performance : liberer la memoire")
        self.boost_btn.setObjectName("Orange")
        self.boost_btn.clicked.connect(self._boost)
        row.addWidget(self.mode_lbl)
        row.addWidget(self.boost_btn, 1)
        lay.addLayout(row)

    def update_stats(self, data):
        cpu = data.get("cpu") or 0
        ram = data.get("ram_gb")
        total = data.get("ram_total_gb")
        self.bars["CPU"].setValue(int(cpu))
        self.lbls["CPU"].setText("CPU {:.0f} %".format(cpu))
        if ram is not None and total:
            self.bars["RAM"].setValue(int(ram / total * 100))
            self.lbls["RAM"].setText("RAM {:.1f} / {:.0f} Go".format(ram, total))
        disk = data.get("disk")
        if disk is not None:
            self.bars["Disque"].setValue(int(disk))
            self.lbls["Disque"].setText("Disque {:.0f} %".format(disk))
        temp = data.get("temp")
        if temp is not None:
            self.bars["Temperature"].setValue(min(100, int(temp)))
            self.lbls["Temperature"].setText("Temperature {:.0f}°C".format(temp))
        else:
            self.lbls["Temperature"].setText("Temperature : non accessible")
        self.cpu_chart.add(cpu)
        self.ram_chart.add(self.bars["RAM"].value())

    def _boost(self):
        freed = boost_ram()
        self.mode_lbl.setText("Mode : Jeu / Performance ({} processus)".format(freed))


# ============================================================
# ONGET 3 : LECTEUR MULTIMEDIA (SMTC Windows)
# ============================================================
class MediaTab(Card):
    def __init__(self, media, parent=None):
        super().__init__(parent)
        self.media = media
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(12)

        self.cover = QLabel("♪")
        self.cover.setFixedSize(100, 100)
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setStyleSheet(
            "background:#0A0A0C; border:1px solid #242429; border-radius:12px;"
            "font-size:40px; color:#38E8B0;")
        lay.addWidget(self.cover)

        right = QVBoxLayout()
        right.setSpacing(3)
        self.title = QLabel("Aucune lecture detectee")
        self.title.setStyleSheet("font-size:15px; font-weight:700;")
        self.artist = QLabel("Lance Spotify, VLC... le titre s'affiche via SMTC")
        self.artist.setObjectName("Muted")
        self.artist.setWordWrap(True)
        right.addWidget(self.title)
        right.addWidget(self.artist)

        self.volume = QSlider(Qt.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(50)
        self.volume.setFixedWidth(180)
        self.volume.valueChanged.connect(self._on_volume)
        vol_row = QHBoxLayout()
        vol_row.addWidget(QLabel("🔊"))
        vol_row.addWidget(self.volume)
        vol_row.addStretch(1)
        right.addLayout(vol_row)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        for key, label in (("prev", "⏮"), ("play", "⏯"), ("next", "⏭"),
                           ("mute", "🔇")):
            btn = QPushButton(label)
            btn.setFixedSize(42, 30)
            btn.clicked.connect(lambda _=False, k=key: self._control(k))
            btns.addWidget(btn)
        btns.addStretch(1)
        right.addLayout(btns)
        right.addStretch(1)
        lay.addLayout(right, 1)

    def update_media(self, info):
        if info.get("title"):
            self.title.setText(info["title"])
            self.artist.setText(info.get("artist") or "")
            state = "Lecture en cours" if info.get("playing") else "En pause"
            self.cover.setText("♪" if info.get("playing") else "⏸")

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
# ONGET 4 : BUDGET & ARGENT
# ============================================================
class BalanceChart(QWidget):
    """Courbe du solde : monte (entree), descend (depense)."""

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
        path_y = [h - 6 - (b / top) * (h - 14) for _, b, _ in self._points]
        # ligne du solde
        from PySide6.QtGui import QPainterPath, QPen
        path = QPainterPath()
        for i, y in enumerate(path_y):
            x = i * step
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        # remplissage
        fill = QPainterPath(path)
        fill.lineTo(w, h)
        fill.lineTo(0, h)
        fill.closeSubpath()
        from PySide6.QtGui import QLinearGradient
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor(56, 232, 176, 80))
        grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawPath(fill)
        p.setPen(QPen(QColor(ACCENT), 1.8))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        # ligne du budget initial
        budget_y = h - (self._points[0][2] / top) * (h - 14) - 6
        if self._points[0][2]:
            p.setPen(QColor("#3a3a40"))
            p.drawLine(0, int(budget_y), w, int(budget_y))
        p.end()


class BudgetTab(Card):
    def __init__(self, budget, parent=None):
        super().__init__(parent)
        self.budget = budget
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.amount = QDoubleSpinBox()
        self.amount.setRange(0, 100000000)
        self.amount.setDecimals(0)
        self.amount.setPrefix("Budget du jour / Entree : ")
        self.amount.setSuffix(" " + self.budget.currency)
        self.validate = QPushButton("Valider")
        self.validate.setObjectName("Accent")
        self.validate.clicked.connect(self._on_validate)
        row.addWidget(self.amount, 1)
        row.addWidget(self.validate)
        lay.addLayout(row)

        row2 = QHBoxLayout()
        row2.setSpacing(6)
        self.exp_label = QLineEdit()
        self.exp_label.setPlaceholderText("Depense / prix demande (ex : taxi)")
        self.exp_amount = QDoubleSpinBox()
        self.exp_amount.setRange(0, 100000000)
        self.exp_amount.setDecimals(0)
        self.exp_amount.setPrefix("-")
        self.exp_amount.setSuffix(" " + self.budget.currency)
        self.exp_add = QPushButton("Ajouter depense")
        self.exp_add.setObjectName("Orange")
        self.exp_add.clicked.connect(self._on_expense)
        row2.addWidget(self.exp_label, 1)
        row2.addWidget(self.exp_amount)
        row2.addWidget(self.exp_add)
        lay.addLayout(row2)

        mid = QHBoxLayout()
        mid.setSpacing(8)
        self.history = QListWidget()
        self.history.setFixedWidth(190)
        mid.addWidget(self.history)
        right_col = QVBoxLayout()
        self.chart = BalanceChart()
        right_col.addWidget(self.chart, 1)
        self.balance_lbl = QLabel("Reste : --")
        self.balance_lbl.setStyleSheet("font-size:14px; font-weight:700;")
        self.spent_lbl = QLabel("Depense aujourd'hui : --")
        self.spent_lbl.setObjectName("Muted")
        right_col.addWidget(self.balance_lbl)
        right_col.addWidget(self.spent_lbl)
        mid.addLayout(right_col, 1)
        lay.addLayout(mid, 1)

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
        history = self.history
        history.clear()
        for tr in self.budget.transactions():
            sign = "+" if tr["type"] == "in" else "-"
            QListWidgetItem("{} {} {:.0f} {}  ({})".format(
                tr["time"], sign, float(tr["amount"]), cur, tr["label"]), history)
        points = [("Depart", self.budget.budget(), self.budget.budget())]
        solde = self.budget.budget()
        for tr in self.budget.transactions():
            solde += float(tr["amount"]) if tr["type"] == "in" else -float(tr["amount"])
            points.append((tr["label"], solde, self.budget.budget()))
        self.chart.set_points(points)
        pct = self.budget.remaining_pct()
        ok = solde >= 0
        self.balance_lbl.setText(
            "Reste : {:.0f} {} ({:.0f} %)".format(solde, cur, pct))
        self.balance_lbl.setStyleSheet(
            "font-size:14px; font-weight:700; color:{};".format(
                "#38E8B0" if ok else "#FF6B2B"))
        self.spent_lbl.setText(
            "Depense aujourd'hui : {:.0f} {}".format(self.budget.spent(), cur))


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


class ShelfTab(Card):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)
        hint = QLabel("Glisse des fichiers ici. 1 clic = ouvrir ; "
                      "re-glisse-les vers une autre app. Session en cours.")
        hint.setObjectName("Muted")
        lay.addWidget(hint)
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
        lay.addLayout(row, 1)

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
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass


# ============================================================
# ONGET 6 : ASSISTANT VOCAL NOVA
# ============================================================
class VoiceTab(Card):
    listening_changed = Signal(bool)

    def __init__(self, budget, media, parent=None):
        super().__init__(parent)
        self.budget = budget
        self.media = media
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)

        self.wave = WaveWidget()
        lay.addWidget(self.wave, 1)

        self.live = QLabel("Clique Micro et parle, ou tape une commande "
                           "(essai : quel est mon budget restant ? / mets pause)")
        self.live.setObjectName("Muted")
        self.live.setWordWrap(True)
        lay.addWidget(self.live)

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
        lay.addLayout(row)

        self._worker = None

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
        self.setFixedSize(680, 310)
        self.setObjectName("Drawer")

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(5)

        # ---------- en-tete ----------
        header = QHBoxLayout()
        header.setSpacing(8)
        self.head_eyes = EyesWidget(38, 12)
        header.addWidget(self.head_eyes)
        self.tab_title = QLabel("Home & Meteo")
        self.tab_title.setObjectName("HeaderTitle")
        header.addWidget(self.tab_title)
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
        dock_pill.setFixedHeight(44)
        dock = QHBoxLayout(dock_pill)
        dock.setContentsMargins(14, 3, 14, 3)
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
        root.addWidget(dock_pill)
        self._dock_btns["home"].setChecked(True)

    def _select_tab(self, index, name):
        self.stack.setCurrentIndex(index)
        self.tab_title.setText(name)
