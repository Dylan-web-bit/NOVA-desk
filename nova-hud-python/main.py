# ============================================================
# NOVA HUD - main.py (point d'entree)
# Encoche feline lumineuse anquee en haut au centre de l'ecran,
# tiroir 680x310 a 6 onglets, raccourci global Ctrl+Espace.
# Lancement : python main.py
# ============================================================
import sys


def main():
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print("PySide6 manquant. Installe les dependances :")
        print("    pip install -r requirements.txt")
        sys.exit(1)

    from nova.hud_window import HudWindow

    app = QApplication(sys.argv)
    app.setApplicationName("NOVA HUD")
    app.setQuitOnLastWindowClosed(False)
    win = HudWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
