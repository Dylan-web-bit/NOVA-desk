# ============================================================
# NOVA - media_keys.py
# Touches media Windows virtuelles via ctypes (sans dependance).
# Fonctionne avec Spotify, VLC, lecteurs courants.
# ============================================================
import ctypes
import sys

IS_WIN = sys.platform == "win32"

VK = {
    "prev": 0xB1,
    "play": 0xB3,
    "next": 0xB2,
    "mute": 0xAD,
    "voldown": 0xAE,
    "volup": 0xAF,
}


def media_key(name):
    if not IS_WIN:
        return None
    code = VK.get(name)
    if code is None:
        return None
    user32 = ctypes.windll.user32
    KEYEVENTF_KEYUP = 0x0002
    user32.keybd_event(code, 0, 0, 0)
    user32.keybd_event(code, 0, KEYEVENTF_KEYUP, 0)
    return True


def boost_ram():
    """Mode Jeu / Boost : demande a Windows de vider les pages de
    travail des processus (EmptyWorkingSet). Meilleur effet en
    administrateur ; sans danger, aucune donnee n'est perdue."""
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
    for proc in psutil.process_iter(["pid"]):
        try:
            if proc.info["pid"] == me:
                continue
            handle = kernel32.OpenProcess(
                PROCESS_SET_QUOTA | PROCESS_QUERY_INFORMATION, False, proc.info["pid"])
            if handle:
                if psapi.EmptyWorkingSet(handle):
                    count += 1
                kernel32.CloseHandle(handle)
        except (psutil.Error, OSError, AttributeError):
            continue
    return count
