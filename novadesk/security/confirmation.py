"""Barriere de confirmation pour toute action sensible.

Un thread de travail signale la demande a l'interface (signal Qt) et attend
une reponse. L'interface affiche un dialogue et resolve l'evenement.
"""
import threading

from PySide6.QtCore import QObject, Signal


class ConfirmationGate(QObject):
    """Point de passage unique entre un worker et la confirmation utilisateur."""

    requested = Signal(str, str)  # (titre, description)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._event = threading.Event()
        self._result = False
        self.default_timeout = 120

    def confirm(self, title: str, description: str, timeout: int = None) -> bool:
        """Appele depuis un worker : bloque jusqu'a la reponse utilisateur."""
        self._result = False
        self._event.clear()
        self.requested.emit(title, description)
        return self._event.wait(
            self.default_timeout if timeout is None else timeout
        ) and self._result

    def resolve(self, accepted: bool):
        """Appele depuis le thread UI apres le dialogue."""
        self._result = accepted
        self._event.set()
