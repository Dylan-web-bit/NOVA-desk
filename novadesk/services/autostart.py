"""Demarrage automatique avec Windows (cle Run HKCU, sans droits admin)."""
import os
import sys

from novadesk.core.logging_setup import get_child

log = get_child("autostart")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "NOVA DESK"


def set_autostart(enabled: bool) -> bool:
    try:
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                if enabled:
                    if getattr(sys, "frozen", False):
                        exe = f'"{sys.executable}"'
                    else:
                        main = os.path.join(
                            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                            "main.py",
                        )
                        exe = f'"{sys.executable}" "{main}"'
                    winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, exe)
                else:
                    try:
                        winreg.DeleteValue(key, VALUE_NAME)
                    except FileNotFoundError:
                        pass
            return True
        return False
    except Exception as exc:
        log.warning("Autostart impossible: %s", exc)
        return False
