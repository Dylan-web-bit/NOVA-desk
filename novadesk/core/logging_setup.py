"""Journalisation centralisee avec rotation."""
import logging
from logging.handlers import RotatingFileHandler

from novadesk import APP_NAME
from novadesk.core.paths import ensure_dirs

_logger = None


def get_logger(name: str = APP_NAME) -> logging.Logger:
    global _logger
    if _logger is None:
        logs_dir = ensure_dirs()["logs"]
        _logger = logging.getLogger(name)
        _logger.setLevel(logging.INFO)
        handler = RotatingFileHandler(
            logs_dir / "novadesk.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        _logger.addHandler(handler)
    return _logger


def get_child(name: str) -> logging.Logger:
    return get_logger().getChild(name)
