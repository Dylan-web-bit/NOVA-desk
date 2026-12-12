# ============================================================
# NOVA HUD - main.py (point d'entree)
# Encoche retro noir & bleu (yeux bleus clignants) collee en
# haut au centre de l'ecran ; au survol / Ctrl+Espace elle
# s'ouvre en carte flottante 680px a 6 onglets.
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
