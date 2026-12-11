"""Module Minuteur : durations personnalisables + notification de fin."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QGroupBox, QHBoxLayout, QLabel, QPushButton, QRadioButton, QSpinBox,
    QVBoxLayout, QWidget,
)

from novadesk.utils import format_duration


class TimerPage(QWidget):
    PRESETS = [("5 min", 300), ("15 min", 900), ("25 min", 1500), ("45 min", 2700), ("60 min", 3600)]

    def __init__(self, engine, notify=None, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.notify = notify

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        self.digits = QLabel("00:00")
        self.digits.setObjectName("TimerDigits")
        self.digits.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.digits)

        presets = QGroupBox("Duree")
        p_lay = QHBoxLayout(presets)
        self._preset_buttons = []
        for label, secs in self.PRESETS:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _=False, s=secs: self.choose_duration(s))
            p_lay.addWidget(btn)
            self._preset_buttons.append((btn, secs))
        lay.addWidget(presets)

        custom = QGroupBox("Personnalise")
        c_lay = QHBoxLayout(custom)
        self.h_spin = QSpinBox(); self.h_spin.setRange(0, 23); self.h_spin.setSuffix(" h")
        self.m_spin = QSpinBox(); self.m_spin.setRange(0, 59); self.m_spin.setSuffix(" min")
        self.s_spin = QSpinBox(); self.s_spin.setRange(0, 59); self.s_spin.setSuffix(" s")
        self.m_spin.setValue(10)
        for w in (self.h_spin, self.m_spin, self.s_spin):
            c_lay.addWidget(w)
        apply_btn = QPushButton("Appliquer")
        apply_btn.clicked.connect(self._apply_custom)
        c_lay.addWidget(apply_btn)
        lay.addWidget(custom)

        buttons = QHBoxLayout()
        self.start_btn = QPushButton("Demarrer")
        self.start_btn.setObjectName("Primary")
        self.start_btn.clicked.connect(self._start_pause_resume)
        reset_btn = QPushButton("Reinitialiser")
        reset_btn.clicked.connect(self._reset)
        buttons.addWidget(self.start_btn, 1)
        buttons.addWidget(reset_btn)
        lay.addLayout(buttons)

        self.state_label = QLabel("")
        self.state_label.setObjectName("Muted")
        self.state_label.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.state_label)
        lay.addStretch(1)

        self.engine.tick.connect(self._on_tick)
        self.engine.state_changed.connect(self._on_state)
        self.engine.finished.connect(self._on_finished)

    def choose_duration(self, seconds):
        if self.engine.state == "idle":
            self.engine.set_duration(seconds)
            for btn, s in self._preset_buttons:
                btn.setChecked(s == seconds)

    def _apply_custom(self):
        if self.engine.state == "idle":
            secs = self.h_spin.value() * 3600 + self.m_spin.value() * 60 + self.s_spin.value()
            self.choose_duration(secs)

    def _start_pause_resume(self):
        st = self.engine.state
        if st == "idle":
            self.engine.start()
        elif st == "running":
            self.engine.pause()
        else:
            self.engine.resume()

    def _reset(self):
        self.engine.reset()

    def _on_tick(self, remaining):
        self.digits.setText(format_duration(remaining))

    def _on_state(self, state):
        texts = {"idle": "Inactif", "running": "En cours...", "paused": "En pause"}
        self.state_label.setText(texts.get(state, ""))
        self.start_btn.setText(
            {"idle": "Demarrer", "running": "Pause", "paused": "Reprise"}.get(state, "Demarrer")
        )

    def _on_finished(self):
        self.digits.setText("00:00")
        if self.notify:
            self.notify("Minuteur NOVA DESK", "Le temps imparti est ecoule !")
