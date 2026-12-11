import platform
from pathlib import Path


def format_bytes(n: float) -> str:
    for unit in ("o", "Ko", "Mo", "Go", "To"):
        if abs(n) < 1024.0:
            return f"{n:,.1f} {unit}".replace(",", " ")
        n /= 1024.0
    return f"{n:,.1f} Po"


def format_duration(seconds: float) -> str:
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def human_speed(bps: float) -> str:
    return f"{format_bytes(bps)}/s"


def sanitize_filename(name: str) -> str:
    bad = '<>:"/\\|?*\0'
    name = "".join(c for c in name if c not in bad and ord(c) > 31).strip()
    name = name.replace("..", "")
    return (name or "sans_nom")[:150]


def open_in_explorer(path: Path):
    import subprocess
    import sys
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", str(path)])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path.parent)])


def is_windows() -> bool:
    return platform.system() == "Windows"
