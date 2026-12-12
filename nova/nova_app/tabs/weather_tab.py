# ============================================================
# NOVA - tabs/weather_tab.py
# Meteo : temperature, description, humidite, vent, min/max,
# selection de ville (Open-Meteo, gratuit, sans cle API).
# ============================================================
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from nova_app.widgets import Card


class WeatherTab(Card):
    def __init__(self, on_city_changed, parent=None):
        super().__init__(parent)
        self._on_city_changed = on_city_changed
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.city_input = QLineEdit()
        self.city_input.setPlaceholderText("Ville (ex : Paris)")
        self.city_btn = QPushButton("Actualiser")
        self.city_btn.setObjectName("Accent")
        self.city_btn.clicked.connect(self._change_city)
        self.city_input.returnPressed.connect(self._change_city)
        row.addWidget(self.city_input, 1)
        row.addWidget(self.city_btn)
        lay.addLayout(row)

        self.big = QLabel("-- degres")
        self.big.setStyleSheet("font-size:30px; font-weight:700;")
        lay.addWidget(self.big)
        self.desc = QLabel("Tape une ville puis clique Actualiser")
        self.desc.setObjectName("Muted")
        lay.addWidget(self.desc)

        info = QHBoxLayout()
        self.humidity = QLabel("Humidite : --")
        self.wind = QLabel("Vent : --")
        self.minmax = QLabel("Min / Max : --")
        for lbl in (self.humidity, self.wind, self.minmax):
            lbl.setObjectName("Muted")
            info.addWidget(lbl)
        info.addStretch(1)
        lay.addLayout(info)
        lay.addStretch(1)

    def _change_city(self):
        city = self.city_input.text().strip()
        if city:
            self._on_city_changed(city)

    def update_weather(self, data):
        self.big.setText("{:.1f} degres".format(data.get("temp") or 0))
        self.desc.setText("{} - {}".format(data.get("city", ""),
                                           data.get("desc", "")))
        self.humidity.setText("Humidite : {} %".format(data.get("humidity") or "--"))
        self.wind.setText("Vent : {} km/h".format(data.get("wind") or "--"))
        self.minmax.setText("Min / Max : {} / {} degres".format(
            data.get("tmin") if data.get("tmin") is not None else "--",
            data.get("tmax") if data.get("tmax") is not None else "--"))

    def weather_failed(self, message):
        self.desc.setText(message)
