# ============================================================
# NOVA - tabs/perf_tab.py
# Performance PC : jauges CPU / RAM / Disque / Temperature,
# courbes temps reel CPU et RAM, mode Jeu / Boost (orange).
# ============================================================
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout,
)

from nova_app.media_keys import boost_ram
from nova_app.widgets import Card, Sparkline


def _gauge(title):
    wrap = QVBoxLayout()
    wrap.setSpacing(1)
    lbl = QLabel(title)
    lbl.setObjectName("Muted")
    bar = QProgressBar()
    bar.setRange(0, 100)
    bar.setValue(0)
    wrap.addWidget(lbl)
    wrap.addWidget(bar)
    return wrap, bar, lbl


class PerfTab(Card):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)

        grid = QGridLayout()
        grid.setSpacing(8)
        w1, self.cpu_bar, self.cpu_lbl = _gauge("CPU")
        w2, self.ram_bar, self.ram_lbl = _gauge("RAM")
        w3, self.disk_bar, self.disk_lbl = _gauge("Disque")
        w4, self.temp_bar, self.temp_lbl = _gauge("Temperature")
        grid.addLayout(w1, 0, 0)
        grid.addLayout(w2, 0, 1)
        grid.addLayout(w3, 1, 0)
        grid.addLayout(w4, 1, 1)
        lay.addLayout(grid)

        charts = QHBoxLayout()
        charts.setSpacing(8)
        self.cpu_chart = Sparkline(maximum=60)
        self.ram_chart = Sparkline(maximum=60)
        charts.addWidget(self.cpu_chart, 1)
        charts.addWidget(self.ram_chart, 1)
        lay.addLayout(charts, 1)

        row = QHBoxLayout()
        self.boost_btn = QPushButton("Jeu / Boost : liberer la memoire")
        self.boost_btn.setObjectName("Orange")
        self.boost_btn.clicked.connect(self._boost)
        self.boost_info = QLabel("")
        self.boost_info.setObjectName("Muted")
        row.addWidget(self.boost_btn)
        row.addWidget(self.boost_info, 1)
        lay.addLayout(row)

    def update_stats(self, data):
        cpu = data.get("cpu") or 0
        ram = data.get("ram") or 0
        self.cpu_bar.setValue(int(cpu))
        self.cpu_lbl.setText("CPU {:.0f} %".format(cpu))
        self.ram_bar.setValue(int(ram))
        self.ram_lbl.setText("RAM {:.0f} %".format(ram))
        disk = data.get("disk")
        if disk is not None:
            self.disk_bar.setValue(int(disk))
            self.disk_lbl.setText("Disque {:.0f} %".format(disk))
        temp = data.get("temp")
        if temp is not None:
            self.temp_bar.setValue(min(100, int(temp)))
            self.temp_lbl.setText("Temperature {:.0f} C".format(temp))
        else:
            self.temp_bar.setValue(0)
            self.temp_lbl.setText("Temperature : capteur non accessible")
        self.cpu_chart.add(cpu)
        self.ram_chart.add(ram)

    def _boost(self):
        freed = boost_ram()
        self.boost_info.setText(
            "{} processus alleges{}".format(
                freed, "" if freed else " (lance NOVA en administrateur pour tout liberer)"))
