# ============================================================
# NOVA - weather.py
# Meteo gratuite via Open-Meteo (sans cle API, sans compte).
# Geocodage de la ville puis previsions ; tout dans un QThread.
# ============================================================
import json
import urllib.request

from PySide6.QtCore import QThread, Signal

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


def describe(code):
    return CODES.get(code, "Meteo inconnue")


class WeatherWorker(QThread):
    updated = Signal(dict)   # {city, temp, desc, humidity, wind, tmax, tmin}
    failed = Signal(str)

    def __init__(self, city, parent=None):
        super().__init__(parent)
        self._city = city

    def _fetch(self, url):
        req = urllib.request.Request(url, headers={"User-Agent": "NOVA/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def run(self):
        try:
            geo = self._fetch(GEO_URL.format(city=urllib.request.quote(self._city)))
            results = geo.get("results")
            if not results:
                self.failed.emit("Ville introuvable : " + self._city)
                return
            loc = results[0]
            fc = self._fetch(FORECAST_URL.format(
                lat=loc["latitude"], lon=loc["longitude"]))
            cur = fc.get("current", {})
            daily = fc.get("daily", {})
            self.updated.emit({
                "city": loc.get("name", self._city),
                "temp": cur.get("temperature_2m"),
                "desc": describe(cur.get("weather_code", -1)),
                "humidity": cur.get("relative_humidity_2m"),
                "wind": cur.get("wind_speed_10m"),
                "tmax": (daily.get("temperature_2m_max") or [None])[0],
                "tmin": (daily.get("temperature_2m_min") or [None])[0],
            })
        except Exception as exc:
            self.failed.emit("Meteo indisponible (Internet ?) : " + str(exc))
