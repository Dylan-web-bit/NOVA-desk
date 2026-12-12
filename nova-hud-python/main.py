# ============================================================
# NOVA HUD - main.py (point d'entree)
# "Desktop Island" : encoche 82x28 (yeux bleus neon clignants)
# collee en haut au centre de l'ecran ; AU CLIC ou Ctrl+Espace
# elle s'ouvre en tiroir 620x292 colle au bord haut, avec
# 6 onglets (Home, Systeme, Media, Budget, Etagere, NOVA).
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
