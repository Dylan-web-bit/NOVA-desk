"""Module Statistiques : indicateurs temps reel + mini-graphes."""
from PySide6.QtWidgets import (
    QGridLayout, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget,
)

from novadesk.ui.widgets import LabeledBar, Sparkline
from novadesk.utils import format_bytes, human_speed


class StatsPage(QWidget):
    def __init__(self, show_temperatures=True, parent=None):
        super().__init__(parent)
        self.show_temperatures = show_temperatures

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        grid = QGridLayout()
        self.cpu_bar = LabeledBar("Processeur")
        self.ram_bar = LabeledBar("Memoire RAM")
        self.disk_bar = LabeledBar("Stockage")
        grid.addWidget(self.cpu_bar, 0, 0)
        grid.addWidget(self.ram_bar, 1, 0)
        grid.addWidget(self.disk_bar, 2, 0)
        lay.addLayout(grid)

        self.cpu_graph = Sparkline()
        self.ram_graph = Sparkline(color="#4cc38a")
        self.cpu_title = QLabel("CPU - historique")
        self.cpu_title.setObjectName("Muted")
        self.ram_title = QLabel("RAM - historique")
        self.ram_title.setObjectName("Muted")
        lay.addWidget(self.cpu_title)
        lay.addWidget(self.cpu_graph)
        lay.addWidget(self.ram_title)
        lay.addWidget(self.ram_graph)

        infos = QGridLayout()
        self.battery_label = QLabel("Batterie : -")
        self.disk_label = QLabel("Disque : -")
        self.net_label = QLabel("Reseau : -")
        self.temp_label = QLabel("")
        self.temp_label.setObjectName("Muted")
        self.temp_label.setWordWrap(True)
        infos.addWidget(self.battery_label, 0, 0)
        infos.addWidget(self.disk_label, 0, 1)
        infos.addWidget(self.net_label, 1, 0)
        infos.addWidget(self.temp_label, 2, 0, 1, 2)
        lay.addLayout(infos)
        lay.addStretch(1)

        self._cpu_hist, self._ram_hist = [], []

    def update_stats(self, data: dict):
        self.cpu_bar.set_percent(data.get("cpu_percent", 0))
        self.ram_bar.set_percent(
            data.get("ram_percent", 0),
            f"{format_bytes(data.get('ram_used', 0))} / {format_bytes(data.get('ram_total', 0))}",
        )
        self.disk_bar.set_percent(
            data.get("disk_percent", 0),
            f"{format_bytes(data.get('disk_free', 0))} libres / {format_bytes(data.get('disk_total', 0))}",
        )
        self._cpu_hist.append(data.get("cpu_percent", 0))
        self._ram_hist.append(data.get("ram_percent", 0))
        self.cpu_graph.set_data(self._cpu_hist)
        self.ram_graph.set_data(self._ram_hist)

        battery = data.get("battery_percent")
        if battery is None:
            self.battery_label.setText("Batterie : non disponible")
        else:
            plugged = "sur secteur" if data.get("battery_plugged") else "sur batterie"
            self.battery_label.setText(f"Batterie : {battery:.0f} % ({plugged})")
        up, down = data.get("net_up_bps", 0), data.get("net_down_bps", 0)
        self.net_label.setText(
            f"Reseau : monte {human_speed(up)}  |  descente {human_speed(down)}"
        )
        if self.show_temperatures:
            temps = data.get("temperatures") or {}
            if temps:
                shown = list(temps.items())[:4]
                self.temp_label.setText(
                    "Temperature : " + " | ".join(f"{k} {v:.0f} C" for k, v in shown)
                )
            else:
                self.temp_label.setText(
                    "Temperature : capteurs non accessibles sur ce materiel"
                )
