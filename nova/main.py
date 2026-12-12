# ============================================================
# NOVA - main.py (point d'entree)
# Encoche flottante facon Dynamic Island : yeux vivants,
# panneau 720x320, 7 onglets, raccourci Ctrl+Espace.
# ============================================================
import sys


def main():
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print("PySide6 manquant. Installe les dependances :")
        print("    pip install -r requirements.txt")
        sys.exit(1)

    from nova_app.notch import HudWindow

    app = QApplication(sys.argv)
    app.setApplicationName("NOVA")
    win = HudWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
