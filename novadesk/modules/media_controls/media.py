"""Commandes multimedia universelles : touches virtuelles Windows.

Fonctionne avec Spotify, VLC, Windows Media Player, navigateurs, etc.
car les lecteurs modernes ecoutent les touches VK_MEDIA_*.
"""
import sys


def send_key(vk_code: int) -> bool:
    """Envoie une pression/relachement de touche virtuelle (Windows)."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        user32 = ctypes.windll.user32
        user32.keybd_event(vk_code, 0, 0, 0)
        user32.keybd_event(vk_code, 0, 2, 0)  # KEYEVENTF_KEYUP
        return True
    except Exception:
        return False


VK_PLAY_PAUSE = 0xB3
VK_NEXT = 0xB0
VK_PREVIOUS = 0xB1
VK_STOP = 0xB2
VK_VOLUME_UP = 0xAF
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_MUTE = 0xAD


def send_key_direction(direction: str) -> bool:
    codes = {"up": VK_VOLUME_UP, "down": VK_VOLUME_DOWN, "mute": VK_VOLUME_MUTE}
    code = codes.get(direction)
    return send_key(code) if code else False


def play_pause():
    return send_key(VK_PLAY_PAUSE)


def next_track():
    return send_key(VK_NEXT)


def previous_track():
    return send_key(VK_PREVIOUS)


def stop():
    return send_key(VK_STOP)


def volume_up():
    return send_key(VK_VOLUME_UP)


def volume_down():
    return send_key(VK_VOLUME_DOWN)


def mute():
    return send_key(VK_VOLUME_MUTE)
