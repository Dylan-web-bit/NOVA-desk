"""Chemins applicatifs (donnees dans le profil utilisateur, jamais dans le code)."""
import os
import sys
from pathlib import Path


def app_data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))
    else:
        base = os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))
    return Path(base) / "NovaDesk"


def ensure_dirs() -> dict:
    d = app_data_dir()
    dirs = {
        "root": d,
        "logs": d / "logs",
        "data": d / "data",
        "received": d / "transfers" / "received",
        "share": d / "transfers" / "share",
        "temp": d / "temp",
    }
    for p in dirs.values():
        p.mkdir(parents=True, exist_ok=True)
    return dirs


def asset_path(name: str) -> Path:
    """Ressource embarquee du projet (icone, images)."""
    base = Path(__file__).resolve().parent.parent.parent / "assets"
    if not base.exists():
        import sys
        base = Path(getattr(sys, "_MEIPASS", base)) / "assets"
    return base / name
