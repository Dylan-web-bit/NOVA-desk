"""Test de fumee UI : instancie toute l'application hors ecran (CI)."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def test_app_boots_and_pages_exist():
    from novadesk.app import NovaDeskApp
    app = NovaDeskApp([])
    expected = {"notes", "stats", "control", "media", "ai", "transfer", "timer"}
    assert expected <= set(app.pages)
    assert app.panel.compact is True
    app.panel.expand()
    assert app.panel.compact is False
    app.panel.collapse()
    app.panel.show_animated()
    app.stats_worker.stop()
    app.qapp.processEvents()
