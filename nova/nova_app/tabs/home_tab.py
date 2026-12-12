# ============================================================
# NOVA - tabs/home_tab.py
# Onglet Accueil : horloge, resume meteo, resume systeme.
# ============================================================
import datetime

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout

from nova_app.widgets import Card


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

        grid = QGridLayout()
        grid.setSpacing(2)
        lay.addLayout(grid, 1)
        self.weather_lbl = QLabel("Meteo : chargement...")
        self.weather_lbl.setObjectName("Muted")
        self.sys_lbl = QLabel("Systeme : chargement...")
        self.sys_lbl.setObjectName("Muted")
        self.bat_lbl = QLabel("Batterie : --")
        self.bat_lbl.setObjectName("Muted")
        grid.addWidget(self.weather_lbl, 0, 0)
        grid.addWidget(self.sys_lbl, 1, 0)
        grid.addWidget(self.bat_lbl, 2, 0)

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
        self.weather_lbl.setText(
            "Meteo {} : {:.0f} degres, {}".format(
                data.get("city", ""), data.get("temp") or 0,
                data.get("desc", "")))

    def weather_failed(self, message):
        self.weather_lbl.setText(message)

    def update_stats(self, data):
        cpu = data.get("cpu")
        ram = data.get("ram")
        self.sys_lbl.setText(
            "Systeme : CPU {:.0f} % - RAM {:.0f} %".format(cpu or 0, ram or 0))
        bat = data.get("battery")
        if bat is None:
            self.bat_lbl.setText("Batterie : fixe (PC de bureau)")
        else:
            src = "sur secteur" if data.get("plugged") else "sur batterie"
            self.bat_lbl.setText("Batterie : {:.0f} % ({})".format(bat, src))
