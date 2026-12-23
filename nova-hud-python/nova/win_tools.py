# ============================================================
# NOVA HUD - win_tools.py
# Outils systeme Windows, tous degrades silencieusement :
# - GlobalHotkey   : Ctrl+Espace partout dans Windows
# - StatsWorker    : CPU/RAM (Go)/disque/temperature/batterie (psutil)
# - WeatherWorker  : meteo Open-Meteo (gratuit, sans cle API)
# - MediaWorker    : titre/artist/status via SMTC (winsdk) +
#                    controles via touches media ctypes + volume
# - media_key      : touches media virtuelles (repli)
# - boost_ram      : mode Jeu / Performance (EmptyWorkingSet)
# ============================================================
import asyncio
import ctypes
import sys

from PySide6.QtCore import QThread, Signal

IS_WIN = sys.platform == "win32"

# ------------------------------------------------------------
# TOUCHES MEDIA + VOLUME (ctypes, sans dependance)
# ------------------------------------------------------------
VK = {
    "prev": 0xB1, "play": 0xB3, "next": 0xB2,
    "mute": 0xAD, "voldown": 0xAE, "volup": 0xAF,
}


def media_key(name, repeat=1):
    if not IS_WIN:
        return
    code = VK.get(name)
    if code is None:
        return
    user32 = ctypes.windll.user32
    KEYEVENTF_KEYUP = 0x0002
    for _ in range(repeat):
        user32.keybd_event(code, 0, 0, 0)
        user32.keybd_event(code, 0, KEYEVENTF_KEYUP, 0)


def boost_ram():
    """Mode Jeu / Performance : vide les pages de travail des
    processus (EmptyWorkingSet). Sans danger ; effet maximal
    en administrateur."""
    if not IS_WIN:
        return 0
    import os
    try:
        import psutil
    except ImportError:
        return 0
    kernel32 = ctypes.windll.kernel32
    psapi = ctypes.windll.psapi
    PROCESS_SET_QUOTA = 0x0100
    PROCESS_QUERY_INFORMATION = 0x0400
    count = 0
    me = os.getpid()
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            if proc.info["pid"] == me:
                continue
            nom = (proc.info.get("name") or "").lower()
            if nom.startswith("ollama"):
                continue  # ne jamais vider le modele charge : plus lent
            handle = kernel32.OpenProcess(
                PROCESS_SET_QUOTA | PROCESS_QUERY_INFORMATION, False,
                proc.info["pid"])
            if handle:
                if psapi.EmptyWorkingSet(handle):
                    count += 1
                kernel32.CloseHandle(handle)
        except (psutil.Error, OSError, AttributeError):
            continue
    return count


# ------------------------------------------------------------
# MODE FLUIDE : Performances elevees + priorite Ollama + RAM
# ------------------------------------------------------------
def _fichier_plan():
    import os
    base = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
    return os.path.join(base, "NovaHud", "plan_alimentation.txt")


def _powercfg(*args):
    import subprocess
    r = subprocess.run(["powercfg"] + list(args), capture_output=True,
                       text=True, creationflags=0x08000000, timeout=15)
    return r.stdout or ""


def _plan_actif():
    import re
    m = re.search(r"([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})",
                  _powercfg("/getactivescheme"))
    return m.group(1).lower() if m else None


def _priorite_ollama(haute):
    try:
        import psutil
    except ImportError:
        return 0
    n = 0
    prio = psutil.ABOVE_NORMAL_PRIORITY_CLASS if haute else psutil.NORMAL_PRIORITY_CLASS
    for proc in psutil.process_iter(["name"]):
        try:
            if (proc.info.get("name") or "").lower().startswith("ollama"):
                proc.nice(prio)
                n += 1
        except (psutil.Error, OSError):
            continue
    return n


def mode_fluide_actif():
    import os
    return IS_WIN and os.path.exists(_fichier_plan())


def activer_mode_fluide():
    if not IS_WIN:
        return "Mode fluide : Windows uniquement"
    import os
    parts = []
    # SCHEME_MIN = plan "Performances elevees"
    actuel = _plan_actif()
    if actuel and actuel != "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c":
        os.makedirs(os.path.dirname(_fichier_plan()), exist_ok=True)
        with open(_fichier_plan(), "w", encoding="utf-8") as fh:
            fh.write(actuel)
        _powercfg("/setactive", "SCHEME_MIN")
        if _plan_actif() == "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c":
            parts.append("Performances \u00e9lev\u00e9es")
        else:
            try:
                os.remove(_fichier_plan())
            except OSError:
                pass
    elif actuel:
        parts.append("plan d\u00e9j\u00e0 en Performances \u00e9lev\u00e9es")
    n = _priorite_ollama(True)
    if n:
        parts.append("Ollama prioritaire")
    try:
        boost_ram()
        parts.append("RAM lib\u00e9r\u00e9e")
    except Exception:
        pass
    return "Mode fluide activ\u00e9 : " + (", ".join(parts) or "rien \u00e0 changer") + " \u2713"


def desactiver_mode_fluide():
    if not IS_WIN:
        return ""
    import os
    try:
        with open(_fichier_plan(), "r", encoding="utf-8") as fh:
            ancien = fh.read().strip()
    except OSError:
        ancien = ""
    if ancien:
        _powercfg("/setactive", ancien)
    try:
        os.remove(_fichier_plan())
    except OSError:
        pass
    _priorite_ollama(False)
    return "Mode fluide d\u00e9sactiv\u00e9 : plan d'alimentation restaur\u00e9"


# ------------------------------------------------------------
# RACCOURCI GLOBAL Ctrl+Espace
# ------------------------------------------------------------
HOTKEY_ID = 0x0C0D
WM_HOTKEY = 0x0312
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
VK_SPACE = 0x20


class GlobalHotkey:
    def __init__(self, window, callback):
        self.ok = False
        if IS_WIN:
            try:
                from PySide6.QtCore import (QAbstractNativeEventFilter,
                                            QCoreApplication)
                user32 = ctypes.windll.user32
                if user32.RegisterHotKey(None, HOTKEY_ID,
                                         MOD_CONTROL | MOD_NOREPEAT, VK_SPACE):
                    self.ok = True

                    class _Filter(QAbstractNativeEventFilter):
                        def nativeEventFilter(fself, event_type, message):
                            if event_type == b"windows_generic_MSG":
                                import ctypes.wintypes as wt
                                msg = wt.MSG.from_address(int(message))
                                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                                    callback()
                            return False, 0

                    self.filter = _Filter()
                    QCoreApplication.instance().installNativeEventFilter(self.filter)
            except Exception:
                self.ok = False
        if not self.ok:
            from PySide6.QtGui import QKeySequence, QShortcut
            self.shortcut = QShortcut(QKeySequence("Ctrl+Space"), window)
            self.shortcut.activated.connect(callback)

    def stop(self):
        if self.ok and IS_WIN:
            ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)


# ------------------------------------------------------------
# STATS PC (psutil, 1 mesure/seconde, thread separe)
# ------------------------------------------------------------
class StatsWorker(QThread):
    updated = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        try:
            import psutil
        except ImportError:
            return
        psutil.cpu_percent(interval=None)
        import time
        while not self._stop:
            data = {"cpu": None, "ram_gb": None, "ram_total_gb": None,
                    "disk": None, "disk_gb": None, "disk_total_gb": None,
                    "temp": None, "battery": None,
                    "plugged": None, "freq_ghz": None}
            try:
                data["cpu"] = psutil.cpu_percent(interval=None)
                try:
                    freq = psutil.cpu_freq()
                    if freq is not None and freq.current:
                        data["freq_ghz"] = freq.current / 1000.0
                except (AttributeError, OSError):
                    pass
                vm = psutil.virtual_memory()
                data["ram_gb"] = vm.used / (1024 ** 3)
                data["ram_total_gb"] = vm.total / (1024 ** 3)
                try:
                    part = psutil.disk_partitions()[0]
                    usage = psutil.disk_usage(part.mountpoint)
                    data["disk"] = usage.percent
                    data["disk_gb"] = usage.used / (1024 ** 3)
                    data["disk_total_gb"] = usage.total / (1024 ** 3)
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


# ------------------------------------------------------------
# METEO Open-Meteo (gratuit, sans cle API, thread separe)
# ------------------------------------------------------------
GEO_URL = "https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1&language=fr"
FORECAST_URL = ("https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                "&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
                "&daily=temperature_2m_max,temperature_2m_min,weather_code"
                "&timezone=auto&forecast_days=1")

CODES = {
    0: "Ciel degage", 1: "Plutot clair", 2: "Partiellement nuageux",
    3: "Couvert", 45: "Brouillard", 48: "Brouillard givre",
    51: "Bruine legere", 53: "Bruine", 55: "Bruine forte",
    61: "Pluie legere", 63: "Pluie", 65: "Pluie forte",
    71: "Neige legere", 73: "Neige", 75: "Neige forte",
    80: "Averses", 81: "Averses fortes", 82: "Averses violentes",
    95: "Orage", 96: "Orage grele", 99: "Orage grele fort",
}


def _http_json(url):
    """requests si dispo, sinon urllib (meme resultat)."""
    try:
        import requests
        resp = requests.get(url, timeout=8,
                            headers={"User-Agent": "NOVA-HUD/1.0"})
        resp.raise_for_status()
        return resp.json()
    except ImportError:
        import json as _json
        import urllib.request
        req = urllib.request.Request(
            url, headers={"User-Agent": "NOVA-HUD/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            return _json.loads(resp.read().decode("utf-8"))


class WeatherWorker(QThread):
    updated = Signal(dict)
    failed = Signal(str)

    def __init__(self, city, parent=None):
        super().__init__(parent)
        self._city = city

    def run(self):
        try:
            geo = _http_json(GEO_URL.format(city=self._city.replace(" ", "+")))
            results = geo.get("results")
            if not results:
                self.failed.emit("Ville introuvable : " + self._city)
                return
            loc = results[0]
            fc = _http_json(FORECAST_URL.format(
                lat=loc["latitude"], lon=loc["longitude"]))
            cur = fc.get("current", {})
            daily = fc.get("daily", {})
            code = cur.get("weather_code", -1)
            self.updated.emit({
                "city": loc.get("name", self._city),
                "temp": cur.get("temperature_2m"),
                "desc": CODES.get(code, "Meteo inconnue"),
                "icon": _weather_icon(code),
                "humidity": cur.get("relative_humidity_2m"),
                "wind": cur.get("wind_speed_10m"),
                "tmax": (daily.get("temperature_2m_max") or [None])[0],
                "tmin": (daily.get("temperature_2m_min") or [None])[0],
            })
        except Exception as exc:
            self.failed.emit("Meteo indisponible (Internet ?) : " + str(exc))


def _weather_icon(code):
    if code in (0, 1):
        return "☀"
    if code in (2, 3):
        return "☁"
    if code in (45, 48):
        return "🌫"
    if code in (51, 53, 55, 61, 63, 65, 80, 81, 82):
        return "🌧"
    if code in (71, 73, 75):
        return "🌨"
    if code in (95, 96, 99):
        return "⛈"
    return "🌡"


# ------------------------------------------------------------
# MEDIA : SMTC (winsdk) pour titre/artiste/status + controles
# ctypes. Repli complet si winsdk absent (hors Windows).
# ------------------------------------------------------------
class MediaWorker(QThread):
    updated = Signal(dict)   # {title, artist, playing, smtc}

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        if not IS_WIN:
            return
        MediaManager = self._load_smtc()
        if MediaManager is None:
            # Sans module SMTC : rien a afficher, les boutons restent
            # fonctionnels via les touches media.
            return
        try:
            asyncio.run(self._loop(MediaManager))
        except Exception:
            pass

    @staticmethod
    def _load_smtc():
        """Charge SMTC : winsdk (ancien) ou winrt-* (moderne)."""
        try:
            from winsdk.windows.media.control import (
                GlobalSystemMediaTransportControlsSessionManager)
            return GlobalSystemMediaTransportControlsSessionManager
        except ImportError:
            pass
        try:
            from winrt.windows.media.control import (
                GlobalSystemMediaTransportControlsSessionManager)
            return GlobalSystemMediaTransportControlsSessionManager
        except ImportError:
            return None

    async def _loop(self, MediaManager):
        import time
        manager = await MediaManager.request_async()
        while not self._stop:
            info = {"title": None, "artist": None, "playing": None, "smtc": True,
                    "position": None, "duration": None}
            try:
                session = manager.get_current_session()
                if session is not None:
                    props = await session.try_get_media_properties_async()
                    info["title"] = props.title
                    info["artist"] = props.artist
                    status = session.get_playback_info().playback_status
                    info["playing"] = int(status) == 4  # PLAYING
                    try:
                        timeline = session.get_timeline_properties()
                        info["position"] = timeline.position.total_seconds()
                        info["duration"] = timeline.end_time.total_seconds()
                    except Exception:
                        pass
            except Exception:
                pass
            self.updated.emit(info)
            time.sleep(2)

    # ------- controles (toujours via ctypes : fiable) -------
    def toggle_play(self):
        media_key("play")

    def next_track(self):
        media_key("next")

    def prev_track(self):
        media_key("prev")

    def volume_up(self, steps=2):
        media_key("volup", repeat=steps)

    def volume_down(self, steps=2):
        media_key("voldown", repeat=steps)

    def mute(self):
        media_key("mute")
