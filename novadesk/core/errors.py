"""Gestion centralisee des erreurs : jamais de fermeture brutale."""
import sys
import traceback

from novadesk.core.logging_setup import get_logger

log = get_logger("errors")


class NovaDeskError(Exception):
    """Erreur metier attendue et affichable a l'utilisateur."""


def install_excepthook(notify=None):
    """Remplace le sys.excepthook : log + notification, l'application continue."""

    def hook(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        log.error("Exception non geree:\n%s", text)
        if notify is not None:
            try:
                notify("NOVA DESK - erreur", f"{exc_type.__name__}: {exc_value}")
            except Exception:
                pass

    sys.excepthook = hook
