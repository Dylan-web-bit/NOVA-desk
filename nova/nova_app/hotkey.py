# ============================================================
# NOVA - hotkey.py
# Raccourci global Ctrl+Espace (RegisterHotKey + filtre Qt).
# Repli : QShortcut actif quand la fenetre a le focus.
# ============================================================
import ctypes
import sys

IS_WIN = sys.platform == "win32"

HOTKEY_ID = 0x0BAD
WM_HOTKEY = 0x0312
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
VK_SPACE = 0x20


class GlobalHotkey:
    def __init__(self, window, callback):
        self.ok = False
        if IS_WIN:
            try:
                from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication

                user32 = ctypes.windll.user32
                if user32.RegisterHotKey(None, HOTKEY_ID,
                                         MOD_CONTROL | MOD_NOREPEAT, VK_SPACE):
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
                    QCoreApplication.instance().installNativeEventFilter(self.filter)
            except Exception:
                self.ok = False
        if not self.ok:
            from PySide6.QtGui import QKeySequence, QShortcut
            self.shortcut = QShortcut(QKeySequence("Ctrl+Space"), window)
            self.shortcut.activated.connect(callback)

    def stop(self):
        if self.ok and IS_WIN:
            ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)
