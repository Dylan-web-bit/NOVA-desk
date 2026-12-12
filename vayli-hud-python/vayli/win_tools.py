# ============================================================
# Vayli-HUD - win_tools.py
# Outils specifiques Windows, chacun degrade gracieusement
# si l'API n'est pas disponible (autre OS, droits...).
# ============================================================
import ctypes
import sys

IS_WIN = sys.platform == "win32"

# ---- Touches media Windows (VK codes) -----------------------
VK = {
    "prev": 0xB1,     # piste precedente
    "play": 0xB3,     # lecture / pause
    "next": 0xB2,     # piste suivante
    "mute": 0xAD,     # muet
    "voldown": 0xAE,  # volume -
    "volup": 0xAF,    # volume +
}


def media_key(name):
    """Envoie une touche media virtuelle (fonctionne avec Spotify, VLC...)."""
    if not IS_WIN:
        return
    code = VK.get(name)
    if code is None:
        return
    user32 = ctypes.windll.user32
    KEYEVENTF_KEYUP = 0x0002
    user32.keybd_event(code, 0, 0, 0)
    user32.keybd_event(code, 0, KEYEVENTF_KEYUP, 0)


# ---- Flou d'arriere-plan (acrylic) via DWM ------------------
def apply_blur(window):
    """Applique un flou acrylic derriere la fenetre (Windows 10/11).
    Silencieux en cas d'echec : la transparence CSS/QSS suffit."""
    if not IS_WIN:
        return
    try:
        hwnd = int(window.winId())
        user32 = ctypes.windll.user32
        ACCENT_ENABLE_ACRYLICBLURBEHIND = 4
        # ABGR : alpha 0xCC + couleur du voile (bleu nuit)
        gradient = 0xCC160E0C

        class ACCENTPOLICY(ctypes.Structure):
            _fields_ = [
                ("AccentState", ctypes.c_int),
                ("AccentFlags", ctypes.c_int),
                ("GradientColor", ctypes.c_uint),
                ("AnimationId", ctypes.c_int),
            ]

        class WINCOMPATTRDATA(ctypes.Structure):
            _fields_ = [
                ("Attribute", ctypes.c_int),
                ("Data", ctypes.c_void_p),
                ("SizeOfData", ctypes.c_size_t),
            ]

        accent = ACCENTPOLICY(ACCENT_ENABLE_ACRYLICBLURBEHIND, 2, gradient, 0)
        data = WINCOMPATTRDATA(19, ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p),
                               ctypes.sizeof(accent))
        # SetWindowCompositionAttribute(hwnd=19)
        user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data))
    except Exception:
        pass


# ---- Raccourci global Ctrl+Espace ---------------------------
HOTKEY_ID = 0xB00B
WM_HOTKEY = 0x0312
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
VK_SPACE = 0x20


class GlobalHotkey:
    """Raccourci Ctrl+Espace valable partout dans Windows.
    Utilise RegisterHotKey + un filtre d'evenements Qt.
    Fallback : QShortcut (fonctionne seulement quand l'app a le focus)."""

    def __init__(self, window, callback):
        self.ok = False
        if IS_WIN:
            try:
                from PySide6.QtCore import QAbstractNativeEventFilter

                user32 = ctypes.windll.user32
                if user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_NOREPEAT, VK_SPACE):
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
                    from PySide6.QtCore import QCoreApplication
                    QCoreApplication.instance().installNativeEventFilter(self.filter)
            except Exception:
                self.ok = False
        if not self.ok:
            # Repli : raccourci actif quand la fenetre a le focus
            from PySide6.QtGui import QShortcut, QKeySequence
            self.shortcut = QShortcut(QKeySequence("Ctrl+Space"), window)
            self.shortcut.activated.connect(callback)

    def stop(self):
        if self.ok and IS_WIN:
            ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)
