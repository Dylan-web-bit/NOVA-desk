"""Raccourcis clavier globaux.

Windows : RegisterHotKey + boucle de messages dans un thread dedie.
Autres OS : non supporte (degrade silencieusement ; raccourcis internes Qt only).
"""
import threading

from PySide6.QtCore import QObject, Signal

from novadesk.core.logging_setup import get_child

log = get_child("hotkeys")

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN = 0x1, 0x2, 0x4, 0x8
_NAME_TO_MOD = {"ctrl": MOD_CONTROL, "alt": MOD_ALT, "shift": MOD_SHIFT, "win": MOD_WIN}


def parse_combo(combo: str):
    parts = [p.strip().lower() for p in combo.split("+") if p.strip()]
    mods, key = 0, None
    for p in parts:
        if p in _NAME_TO_MOD:
            mods |= _NAME_TO_MOD[p]
        else:
            key = p
    return mods, key


_VK = {"n": 0x4E, "space": 0x20, "m": 0x4D, "t": 0x54, "l": 0x4C, "d": 0x44, "h": 0x48}


class GlobalHotkeyManager(QObject):
    pressed = Signal(str)  # nom logique du raccourci

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread = None
        self._stop = threading.Event()
        self._hotkeys = {}

    def register(self, name: str, combo: str) -> bool:
        import sys
        if sys.platform != "win32":
            log.info("Hotkey globale '%s' ignoree hors Windows.", combo)
            return False
        mods, key = parse_combo(combo)
        if key is None or key not in _VK:
            log.warning("Raccourci invalide: %s", combo)
            return False
        self._hotkeys[name] = (mods, _VK[key])
        self.restart()
        return True

    def restart(self):
        self.stop()
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        if self._thread is not None:
            self._stop.set()
            self._thread = None

    def _loop(self):
        import ctypes
        import ctypes.wintypes as wt
        user32 = ctypes.windll.user32
        ids = {}
        for i, (name, (mods, vk)) in enumerate(self._hotkeys.items(), start=1):
            if user32.RegisterHotKey(None, i, mods, vk):
                ids[i] = name
            else:
                log.warning("Raccourci deja pris: %s", name)
        msg = wt.MSG()
        while not self._stop.is_set():
            r = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if r <= 0:
                break
            if msg.message == 0x0312:  # WM_HOTKEY
                name = ids.get(msg.wParam)
                if name:
                    self.pressed.emit(name)
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        for i in ids:
            user32.UnregisterHotKey(None, i)
