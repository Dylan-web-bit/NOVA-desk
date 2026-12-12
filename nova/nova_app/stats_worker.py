# ============================================================
# NOVA - stats_worker.py
# Thread psutil : CPU, RAM, disque, temperature, batterie.
# Emet un dictionnaire chaque seconde (jamais de blocage UI).
# ============================================================
import os
import time

from PySide6.QtCore import QThread, Signal

try:
    import psutil
    PSUTIL_OK = True
except ImportError:
    PSUTIL_OK = False


class StatsWorker(QThread):
    updated = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        if not PSUTIL_OK:
            return
        psutil.cpu_percent(interval=None)  # amorce la mesure
        while not self._stop:
            data = {"cpu": None, "ram": None, "disk": None,
                    "temp": None, "battery": None, "plugged": None}
            try:
                data["cpu"] = psutil.cpu_percent(interval=None)
                data["ram"] = psutil.virtual_memory().percent
                try:
                    part = psutil.disk_partitions()[0]
                    data["disk"] = psutil.disk_usage(part.mountpoint).percent
                except Exception:
                    pass
                try:
                    temps = psutil.sensors_temperatures()
                    if temps:
                        for entries in temps.values():
                            if entries:
                                data["temp"] = entries[0].current
                                break
                except (AttributeError, OSError):
                    pass
                try:
                    bat = psutil.sensors_battery()
                    if bat is not None:
                        data["battery"] = bat.percent
                        data["plugged"] = bat.power_plugged
                except (AttributeError, OSError):
                    pass
            except Exception:
                pass
            self.updated.emit(data)
            time.sleep(1)
