# ============================================================
# NOVA HUD - importer_chloe.py
# Importe le cerveau de ton bot Chloé dans NOVA, une seule fois.
#
# Utilisation (PowerShell, dans nova-hud-python) :
#     python importer_chloe.py "C:\chemin\vers\BOT.py"
#
# Le script lit BOT.py, extrait :
#   - le modèle Ollama (OLLAMA_MODEL, ou le .env à côté)
#   - le prompt DM de Chloé (BASE_SYSTEM_PROMPT_DM + RAPPELS/FALLBACKS)
#   - le prompt de scénario de Penny
# et les enregistre dans %LOCALAPPDATA%\NovaHud\ (chloe.json +
# chloe_personas.json). Rien n'est modifié dans BOT.py.
# ============================================================
import sys

from nova.chloe import ChloeBrain, _config_dir, _personas_path


def main():
    if len(sys.argv) < 2:
        print("Utilisation :")
        print('    python importer_chloe.py "C:\\chemin\\vers\\BOT.py"')
        sys.exit(1)
    chemin = sys.argv[1]
    print("Lecture de : {}".format(chemin))
    try:
        res = ChloeBrain.importer_depuis_bot(chemin)
    except Exception as e:
        print("[ERREUR] {}".format(e))
        print("Verifie que tu pointes bien vers le BOT.py du bot Chloé.")
        sys.exit(1)
    print()
    print("[OK] Chloé importée dans NOVA :")
    print("  - Modèle Ollama : {}".format(res["model"]))
    print("  - Serveur       : {}".format(res["host"]))
    print("  - Prompt DM     : {}".format("trouvé" if res["dm"] else "ABSENT"))
    print("  - Prompt Penny  : {}".format(
        "trouvé" if res["scenario"] else "ABSENT"))
    print("  - Rappels DM    : {}".format(res["rappels"]))
    print()
    print("Fichiers écrits :")
    print("  {}".format(res["config"]))
    print("  {}".format(_personas_path()))
    print()
    print("Lance maintenant Ollama (ollama serve ou l'appli),")
    print("puis ouvre NOVA : l'onglet NOVA répondra avec Chloé.")
    print("Si Ollama est éteint, NOVA garde ses commandes locales.")
    print("Dossier de config : {}".format(_config_dir()))


if __name__ == "__main__":
    main()
