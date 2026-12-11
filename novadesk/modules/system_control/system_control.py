"""Controle du PC : volume, luminosite, batterie, raccourcis Windows.

Fonctions degradees proprement hors Windows ou si le materiel refuse.
Les actions sensibles (arret/redemarrage) exigent une confirmation via gate.
"""
import os
import subprocess
import sys


def set_volume_delta(direction: str) -> bool:
    """'up' / 'down' / 'mute' : envoi de touches multimedia (SendInput)."""
    from novadesk.modules.media_controls.media import send_key
    codes = {"up": 0xAF, "down": 0xAE, "mute": 0xAD}
    return send_key(codes[direction])


def get_volume_level():
    """Niveau exact 0-100 via pycaw (optionnel, Windows)."""
    if sys.platform != "win32":
        return None
    try:
        from ctypes import POINTER, cast
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        device = AudioUtilities.GetSpeakers()
        interface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = cast(interface, POINTER(IAudioEndpointVolume))
        return round(volume.GetMasterVolumeLevelScalar() * 100)
    except Exception:
        return None


def set_brightness(value: int) -> bool:
    """Luminosite 0-100 via screen-brightness-control (optionnel)."""
    try:
        import screen_brightness_control as sbc
        sbc.set_brightness(max(0, min(100, int(value))))
        return True
    except Exception:
        return False


def get_brightness():
    try:
        import screen_brightness_control as sbc
        values = sbc.get_brightness()
        return values[0] if values else None
    except Exception:
        return None


def battery_info():
    try:
        import psutil
        b = psutil.sensors_battery()
        if not b:
            return None
        return {
            "percent": b.percent,
            "plugged": b.power_plugged,
            "secsleft": None if b.secsleft in (-1, -2) else b.secsleft,
        }
    except Exception:
        return None


def network_interfaces():
    import psutil
    result = []
    addrs = psutil.net_if_addrs()
    stats = psutil.net_if_stats()
    for name, addr_list in addrs.items():
        ipv4 = next((a.address for a in addr_list if a.family.name == "AF_INET"), None)
        st = stats.get(name)
        result.append(
            {
                "name": name,
                "ip": ipv4,
                "up": bool(st and st.isup),
                "speed_mbps": st.speed if st else 0,
            }
        )
    return result


def open_windows_settings(page: str) -> bool:
    """Ouvre ms-settings:... (Windows 10/11)."""
    if sys.platform != "win32":
        return False
    try:
        os.startfile(f"ms-settings:{page}")  # noqa: S606
        return True
    except Exception:
        return False


SENSITIVE_ACTIONS = {
    "lock": ("Verrouiller la session", "Verrouiller Windows maintenant ?"),
    "restart": ("Redemarrer le PC", "Redemarrer l'ordinateur maintenant ?"),
    "shutdown": ("Eteindre le PC", "Eteindre completement l'ordinateur ?"),
}


def run_sensitive_action(action: str) -> bool:
    """Execue une action sensible. La confirmation est faite par l'appelant."""
    if sys.platform != "win32":
        return False
    try:
        if action == "lock":
            subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"], check=False)
        elif action == "restart":
            subprocess.run(["shutdown", "/r", "/t", "5"], check=False)
        elif action == "shutdown":
            subprocess.run(["shutdown", "/s", "/t", "5"], check=False)
        else:
            return False
        return True
    except Exception:
        return False
