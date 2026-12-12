# ============================================================
# NOVA - storage.py
# Persistance locale simple : %LOCALAPPDATA%/NOVA/storage.json
# (ville meteo, budget du jour, depenses, notes...)
# ============================================================
import json
import os


class Storage:
    def __init__(self):
        base = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
        self._dir = os.path.join(base, "NOVA")
        self._path = os.path.join(self._dir, "storage.json")
        try:
            with open(self._path, "r", encoding="utf-8") as fh:
                self.data = json.load(fh)
        except (OSError, ValueError):
            self.data = {}

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value
        self.save()

    def save(self):
        try:
            os.makedirs(self._dir, exist_ok=True)
            with open(self._path, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, ensure_ascii=False, indent=1)
        except OSError:
            pass
