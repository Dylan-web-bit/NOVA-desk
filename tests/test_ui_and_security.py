"""Tests : themes, barriere de confirmation, securite, autostart stub."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QTimer

from novadesk.ui import theme
from novadesk.security.confirmation import ConfirmationGate
from novadesk.utils import sanitize_filename


def test_theme_builds_for_all_modes():
    for name in ("dark", "light", "custom"):
        qss = theme.build_qss(name, "#ff5500")
        assert "#ff5500" in qss
        assert "QWidget" in qss
    qss = theme.build_qss("dark", "")
    assert "#7c6cff" in qss


def test_confirmation_gate_flow():
    """La barriere bloque le thread appelant (worker) ; l'UI resolve."""
    import threading
    import time
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    gate = ConfirmationGate()
    results = []

    def ask_and_record(out):
        out.append(gate.confirm("Test", "Autoriser ?", timeout=5 if len(results) < 2 else 1))

    t = threading.Thread(target=ask_and_record, args=(results,))
    t.start()
    time.sleep(0.1)
    gate.resolve(True)
    t.join(timeout=5)

    t2 = threading.Thread(target=ask_and_record, args=(results,))
    t2.start()
    time.sleep(0.1)
    gate.resolve(False)
    t2.join(timeout=5)

    t3 = threading.Thread(target=ask_and_record, args=(results,))
    t3.start()
    t3.join(timeout=5)
    assert results == [True, False, False]


def test_sanitize_filename_edge_cases():
    assert sanitize_filename("..") == "sans_nom"
    assert sanitize_filename("mon fichier (1).pdf") == "mon fichier (1).pdf"
    assert sanitize_filename("con.txt") == "con.txt"
    assert "\0" not in sanitize_filename("a\0b")
    assert "/" not in sanitize_filename("a/b\\c")


def test_paths_and_assets():
    from novadesk.core.paths import ensure_dirs, asset_path, app_data_dir
    dirs = ensure_dirs()
    assert dirs["data"].exists() and dirs["logs"].exists()
    assert app_data_dir().name == "NovaDesk"
    assert asset_path("novadesk.png").name == "novadesk.png"
