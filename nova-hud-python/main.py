# ============================================================
# NOVA HUD - main.py (point d'entree)
# "Desktop Island" (v4) : point minimal 24x12 (point bleu
# #38BDF8 avec double lueur) colle en haut au centre de
# l'ecran ; AU SURVOL, au clic ou via Ctrl+Espace il s'ouvre
# en tiroir 560x288 colle au bord haut, avec 5 onglets
# (Home, Systeme, Budget, Etagere, NOVA).
# Lancement : python main.py
# Voix isolee : NOVA.exe --dire "texte" (processus separe,
# utilise par TtsWorker : un plantage de la voix ne peut pas
# fermer NOVA).
# ============================================================
import os
import sys


def _crash_log():
    """Journal de crash dans %LOCALAPPDATA%/NovaHud/crash.log :
    si NOVA plantait, la trace y est ecrite (faulthandler +
    exceptions Python). Ne casse rien si l'ecriture echoue."""
    try:
        import faulthandler
        import tempfile
        import traceback
        dossier = os.path.join(
            os.environ.get("LOCALAPPDATA") or tempfile.gettempdir(),
            "NovaHud")
        os.makedirs(dossier, exist_ok=True)
        fichier = open(os.path.join(dossier, "crash.log"),
                       "a", encoding="utf-8")
        faulthandler.enable(fichier)

        def _hook(kind, value, tb):
            try:
                fichier.write("\n=== EXCEPTION ===\n")
                traceback.print_exception(kind, value, tb, file=fichier)
                fichier.flush()
            except Exception:
                pass
            sys.__excepthook__(kind, value, tb)
        sys.excepthook = _hook
    except Exception:
        pass


def _mode_voix():
    """NOVA.exe --dire "texte" : prononce le texte puis quitte.
    La voix tourne ainsi dans un processus isole : si le moteur
    Windows SAPI5 plante, l'interface NOVA n'est pas touchee.
    Retourne True si le mode voix etait demande."""
    if "--dire" not in sys.argv:
        return False
    idx = sys.argv.index("--dire")
    texte = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else ""
    if not texte:
        sys.exit(1)
    from nova.chloe import dire_texte
    sys.exit(0 if dire_texte(texte) else 1)


def _mode_diagnostic():
    """NOVA.exe --diagnostic : verifie la chaine Ollama locale
    (Ollama local) etape par etape, affiche le rapport dans
    une fenetre (texte selectionnable a copier) et le sauvegarde
    dans %LOCALAPPDATA%/NovaHud/diagnostic_systeme.log."""
    if "--diagnostic" not in sys.argv:
        return False
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
        from PySide6.QtCore import Qt
    except ImportError:
        print("PySide6 manquant. Installe : pip install -r requirements.txt")
        sys.exit(1)
    from nova.chloe import diagnostic_systeme
    app = QApplication(sys.argv)
    try:
        rapport = diagnostic_systeme()
    except Exception as e:
        rapport = "ERREUR pendant le diagnostic : " + repr(e)
    try:
        dossier = os.path.join(
            os.environ.get("LOCALAPPDATA")
            or os.path.expanduser("~"), "NovaHud")
        os.makedirs(dossier, exist_ok=True)
        with open(os.path.join(dossier, "diagnostic_systeme.log"),
                  "a", encoding="utf-8") as fh:
            fh.write(rapport + "\n\n")
    except OSError:
        pass
    box = QMessageBox()
    box.setWindowTitle("NOVA - Diagnostic Ollama local")
    box.setText("Selectionne tout le texte ci-dessous (Ctrl+A) "
                "et copie-le (Ctrl+C), puis envoie-le :\n\n"
                + rapport)
    box.setTextInteractionFlags(Qt.TextSelectableByMouse)
    box.exec()
    sys.exit(0)


def _icon_path():
    """assets/NOVA.ico, marche en dev comme dans le .exe PyInstaller."""
    base = getattr(sys, "_MEIPASS",
                   os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", "NOVA.ico")


def main():
    _crash_log()
    if _mode_voix():
        return
    if _mode_diagnostic():
        return
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print("PySide6 manquant. Installe les dependances :")
        print("    pip install -r requirements.txt")
        sys.exit(1)

    from nova.hud_window import HudWindow

    app = QApplication(sys.argv)
    app.setApplicationName("NOVA HUD")
    icon_path = _icon_path()
    if os.path.exists(icon_path):
        from PySide6.QtGui import QIcon
        app.setWindowIcon(QIcon(icon_path))
    app.setQuitOnLastWindowClosed(False)
    win = HudWindow()
    try:
        app.aboutToQuit.connect(win.budget.flush)
        app.aboutToQuit.connect(win.rappels.flush)
    except Exception:
        pass
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
