"""Collecte des statistiques systeme dans un thread (psutil), hors UI."""
import shutil
import threading

import psutil
from PySide6.QtCore import QObject, Signal


def collect_once() -> dict:
    import os
    root = os.path.abspath(os.sep)
    cpu = psutil.cpu_percent(interval=None)
    mem = psutil.virtual_memory()
    disk = shutil.disk_usage(root)
    battery = psutil.sensors_battery()
    net = psutil.net_io_counters()
    temps = {}
    try:
        for name, entries in (psutil.sensors_temperatures() or {}).items():
            for e in entries:
                if e.current:
                    temps[f"{name} {e.label or ''}".strip()] = e.current
    except Exception:
        temps = {}
    return {
        "cpu_percent": cpu,
        "cpu_freq_mhz": (psutil.cpu_freq().current if psutil.cpu_freq() else None),
        "ram_percent": mem.percent,
        "ram_used": mem.used,
        "ram_total": mem.total,
        "disk_percent": disk.percent,
        "disk_used": disk.used,
        "disk_total": disk.total,
        "disk_free": disk.free,
        "battery_percent": battery.percent if battery else None,
        "battery_plugged": battery.power_plugged if battery else None,
        "battery_secsleft": battery.secsleft if battery else None,
        "net_sent": net.bytes_sent,
        "net_recv": net.bytes_recv,
        "temperatures": temps,
    }


class StatsWorker(QObject):
    updated = Signal(dict)

    def __init__(self, interval=2.0, parent=None):
        super().__init__(parent)
        self.interval = interval
        self._stop = threading.Event()
        self._thread = None
        self._last_net = None

    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def stop(self):
        self._stop.set()

    def _run(self):
        psutil.cpu_percent(interval=None)
        while not self._stop.wait(self.interval):
            try:
                data = collect_once()
                if self._last_net is not None:
                    dt = self.interval
                    data["net_up_bps"] = max(
                        0, (data["net_sent"] - self._last_net[0]) / dt
                    )
                    data["net_down_bps"] = max(
                        0, (data["net_recv"] - self._last_net[1]) / dt
                    )
                else:
                    data["net_up_bps"] = 0.0
                    data["net_down_bps"] = 0.0
                self._last_net = (data["net_sent"], data["net_recv"])
                self.updated.emit(data)
            except Exception:
                continue
