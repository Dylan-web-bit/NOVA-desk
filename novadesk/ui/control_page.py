"""Module Controle du PC : volume, luminosite, batterie, reseau, raccourcis."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton,
    QSlider, QVBoxLayout, QWidget,
)

from novadesk.modules.system_control import system_control as sc


class ControlPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        audio = QLabel("Volume")
        audio.setObjectName("SectionTitle")
        lay.addWidget(audio)
        row = QHBoxLayout()
        minus = QPushButton("-")
        plus = QPushButton("+")
        mute = QPushButton("Muet")
        self.volume_value = QLabel("-")
        for b in (minus, plus, mute):
            b.setFixedWidth(44)
        minus.clicked.connect(lambda: sc.set_volume_delta("down"))
        plus.clicked.connect(lambda: sc.set_volume_delta("up"))
        mute.clicked.connect(lambda: sc.set_volume_delta("mute"))
        row.addWidget(minus)
        row.addWidget(plus)
        row.addWidget(mute)
        row.addWidget(self.volume_value)
        row.addStretch(1)
        lay.addLayout(row)

        bright = QLabel("Luminosite")
        bright.setObjectName("SectionTitle")
        lay.addWidget(bright)
        b_row = QHBoxLayout()
        self.brightness = QSlider(Qt.Horizontal)
        self.brightness.setRange(10, 100)
        self.brightness.sliderReleased.connect(
            lambda: sc.set_brightness(self.brightness.value())
        )
        self.bright_value = QLabel("-")
        b_row.addWidget(self.brightness, 1)
        b_row.addWidget(self.bright_value)
        lay.addLayout(b_row)

        infos = QLabel("Etat")
        infos.setObjectName("SectionTitle")
        lay.addWidget(infos)
        self.battery_label = QLabel("Batterie : -")
        lay.addWidget(self.battery_label)
        self.network = QListWidget()
        self.network.setMaximumHeight(110)
        lay.addWidget(self.network, 1)
        refresh = QPushButton("Actualiser l'etat")
        refresh.clicked.connect(self.refresh_state)
        lay.addWidget(refresh)

        shortcuts = QLabel("Raccourcis systeme")
        shortcuts.setObjectName("SectionTitle")
        lay.addWidget(shortcuts)
        grid = QGridLayout()
        entries = [
            ("Parametres Windows", lambda: sc.open_windows_settings("home")),
            ("Reseau", lambda: sc.open_windows_settings("network")),
            ("Bluetooth", lambda: sc.open_windows_settings("bluetooth")),
            ("Ecran", lambda: sc.open_windows_settings("display")),
            ("Applications", lambda: sc.open_windows_settings("appsfeatures")),
            ("Comptes", lambda: sc.open_windows_settings("accounts")),
        ]
        for i, (label, cb) in enumerate(entries):
            btn = QPushButton(label)
            btn.clicked.connect(cb)
            grid.addWidget(btn, i // 3, i % 3)

        power = QLabel("Alimentation (confirmation obligatoire)")
        power.setObjectName("SectionTitle")
        lay.addWidget(power)
        p_row = QHBoxLayout()
        lock_btn = QPushButton("Verrouiller")
        restart_btn = QPushButton("Redemarrer")
        shutdown_btn = QPushButton("Eteindre")
        shutdown_btn.setObjectName("Danger")
        restart_btn.setObjectName("Danger")
        lock_btn.clicked.connect(lambda: self._sensitive("lock"))
        restart_btn.clicked.connect(lambda: self._sensitive("restart"))
        shutdown_btn.clicked.connect(lambda: self._sensitive("shutdown"))
        p_row.addWidget(lock_btn)
        p_row.addWidget(restart_btn)
        p_row.addWidget(shutdown_btn)
        lay.addLayout(p_row)
        lay.addStretch(1)

        self.refresh_state()

    def refresh_state(self):
        volume = sc.get_volume_level()
        self.volume_value.setText(f"{volume} %" if volume is not None else "touches +/-")
        level = sc.get_brightness()
        if level is not None:
            self.brightness.setEnabled(True)
            self.brightness.blockSignals(True)
            self.brightness.setValue(level)
            self.brightness.blockSignals(False)
            self.bright_value.setText(f"{level} %")
        else:
            self.brightness.setEnabled(False)
            self.bright_value.setText("non pris en charge")
        battery = sc.battery_info()
        if battery:
            plugged = "sur secteur" if battery["plugged"] else "sur batterie"
            self.battery_label.setText(f"Batterie : {battery['percent']:.0f} % ({plugged})")
        else:
            self.battery_label.setText("Batterie : non disponible")
        self.network.clear()
        for iface in sc.network_interfaces():
            ip = iface["ip"] or "-"
            state = "connecte" if iface["up"] else "deconnecte"
            self.network.addItem(f"{iface['name']}  -  {ip}  -  {state}")

    def _sensitive(self, action: str):
        title, text = sc.SENSITIVE_ACTIONS[action]
        confirm = QMessageBox.question(
            self, title, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            if not sc.run_sensitive_action(action):
                QMessageBox.warning(
                    self, title, "Action indisponible sur ce systeme."
                )
