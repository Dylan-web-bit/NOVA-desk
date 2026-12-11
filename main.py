"""Point d'entree NOVA DESK.

Lancement :  python main.py
"""
import sys

from novadesk.core.logging_setup import get_logger


def main() -> int:
    get_logger()
    try:
        from novadesk.app import NovaDeskApp
    except ImportError as exc:
        print(
            "Dependances manquantes. Installez-les avec :\n"
            "    pip install -r requirements.txt\n"
            f"Detail : {exc}"
        )
        return 1
    app = NovaDeskApp(sys.argv)
    return app.run()


if __name__ == "__main__":
    raise SystemExit(main())
