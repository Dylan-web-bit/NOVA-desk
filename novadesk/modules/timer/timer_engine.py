"""Moteur de minuteur : demarrage, pause, reprise, reset, fin avec signal Qt."""
import time

from PySide6.QtCore import QObject, QTimer, Signal


class TimerEngine(QObject):
    tick = Signal(float)      # secondes restantes
    finished = Signal()
    state_changed = Signal(str)  # idle | running | paused

    def __init__(self, parent=None):
        super().__init__(parent)
        self._total = 0.0
        self._remaining = 0.0
        self._state = "idle"
        self._qtimer = QTimer(self)
        self._qtimer.setInterval(250)
        self._qtimer.timeout.connect(self._on_tick)

    @property
    def state(self):
        return self._state

    def set_duration(self, seconds: float):
        if self._state == "idle":
            self._total = max(0.0, seconds)
            self._remaining = self._total
            self.tick.emit(self._remaining)

    def start(self):
        if self._state == "idle" and self._remaining > 0:
            self._deadline = time.monotonic() + self._remaining
            self._state = "running"
            self._qtimer.start()
            self.state_changed.emit(self._state)

    def pause(self):
        if self._state == "running":
            self._remaining = max(0.0, self._deadline - time.monotonic())
            self._qtimer.stop()
            self._state = "paused"
            self.state_changed.emit(self._state)

    def resume(self):
        if self._state == "paused" and self._remaining > 0:
            self._deadline = time.monotonic() + self._remaining
            self._state = "running"
            self._qtimer.start()
            self.state_changed.emit(self._state)

    def reset(self):
        self._qtimer.stop()
        self._state = "idle"
        self._remaining = self._total
        self.tick.emit(self._remaining)
        self.state_changed.emit(self._state)

    def _on_tick(self):
        remaining = max(0.0, self._deadline - time.monotonic())
        self.tick.emit(remaining)
        if remaining <= 0:
            self._qtimer.stop()
            self._state = "idle"
            self._remaining = 0.0
            self.state_changed.emit(self._state)
            self.finished.emit()
