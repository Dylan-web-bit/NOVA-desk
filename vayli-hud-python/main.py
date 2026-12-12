# ============================================================
# Vayli-HUD - main.py (point d'entree)
# Lance l'encoche flottante facon Dynamic Island.
# ============================================================
import sys


def main():
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print("PySide6 manquant. Installe les dependances :")
        print("    pip install -r requirements.txt")
        sys.exit(1)

    from vayli.hud_window import HudWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Vayli-HUD")
    win = HudWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
