"""Parametres applicatifs : JSON persistant + valeurs par defaut."""
import copy
import json
import threading

from novadesk.core.logging_setup import get_child
from novadesk.core.paths import ensure_dirs

log = get_child("settings")

DEFAULTS = {
    "general": {
        "theme": "dark",
        "accent_color": "#7c6cff",
        "start_with_windows": False,
        "start_compact": True,
        "language": "fr",
    },
    "hotkeys": {"toggle_panel": "Ctrl+Alt+N"},
    "stats": {"refresh_seconds": 2, "show_temperatures": True},
    "ai": {
        "provider": "openai_compatible",
        "base_url": "https://api.mistral.ai/v1",
        "model": "mistral-small-latest",
        "max_history": 20,
    },
    "transfer": {"max_file_mb": 500, "session_minutes": 15, "auto_open_received": False},
    "timer": {"notify_when_done": True},
    "ui": {
        "hover_expand": True,
        "collapse_on_leave": True,
        "notch_eyes": True,
        "notch_opacity": 100,
    },
}

_lock = threading.Lock()


class Settings:
    """Acces thread-safe a un fichier JSON de configuration."""

    def __init__(self, path=None):
        if path is None:
            path = ensure_dirs()["data"] / "settings.json"
        self.path = path
        self._data = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self):
        try:
            if self.path.exists():
                with open(self.path, "r", encoding="utf-8") as f:
                    stored = json.load(f)
                self._data = self._deep_merge(copy.deepcopy(DEFAULTS), stored)
        except Exception as exc:
            log.warning("Parametres illisibles (%s), valeurs par defaut.", exc)

    @staticmethod
    def _deep_merge(base, extra):
        for key, value in extra.items():
            if isinstance(value, dict) and isinstance(base.get(key), dict):
                Settings._deep_merge(base[key], value)
            else:
                base[key] = value
        return base

    def save(self):
        with _lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)

    def get(self, dotted_key, default=None):
        node = self._data
        for part in dotted_key.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def set(self, dotted_key, value):
        parts = dotted_key.split(".")
        node = self._data
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value
        self.save()
