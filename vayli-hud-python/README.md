# Vayli-HUD — version Python (PySide6)

Encoche flottante façon **Dynamic Island** pour Windows 10/11, inspirée de Vayli :
une pilule noire semi-transparente collée en haut au centre de l'écran, toujours
au premier plan, qui s'ouvre sur un tiroir d'outils.

**Avantage : si tu as déjà installé NOVA DESK, ton venv contient déjà PySide6.**

## Structure

```
vayli-hud-python/
├── main.py               → point d'entrée
├── requirements.txt
├── README.md
└── vayli/
    ├── __init__.py
    ├── hud_window.py     → fenêtre frameless, always-on-top, double état,
    │                       animation, Ctrl+Espace global, horloge, flou acrylic
    ├── glass.py          → fond rgba(12,14,22,0.88) + contour dégradé
    │                       #00F0FF → #8A2BE2 → #FF36E0, coins 24px
    ├── pulse.py          → onde sonore du micro (30 img/s, auto-extinction
    │                       après 120 s de silence pour économiser le CPU)
    ├── voice.py          → dictée fr-FR + commandes (APPS, handle_command)
    ├── drawer.py         → tiroir : presse-papiers, médias, minuteur,
    │                       notes, étagère glisser-déposer
    └── win_tools.py      → touches média (ctypes), flou DWM, hotkey global
```

## Installation (Windows)

```powershell
cd vayli-hud-python
.venv\Scripts\Activate.ps1        # si tu réutilises le venv de NOVA DESK (à côté)
pip install -r requirements.txt
python main.py
```

Ou avec un nouveau venv :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## Utilisation

- **Survol** de la pilule ou **Ctrl+Espace** → tiroir 540×190
- Souris qui part → la pilule se range
- **Ctrl+Espace** : marche dans tout Windows (jeux inclus)
- **Commandes** : « ouvre calculatrice », « cherche chats », « quelle heure », « date »
- **Personnalisation** : `vayli/voice.py` → `APPS` et `handle_command()`

## Performances

- Micro coupé automatiquement après 120 s de silence
- Presse-papiers surveillé par signal (pas de boucle CPU)
- Aucun thread bloquant : dictée dans un QThread
- Fenêtre `Qt.Tool` : absente de la barre des tâches et d'Alt+Tab

## Limites honnêtes

- La **transcription vocale** passe par le service Google → Internet requis
- Le **titre du morceau** affiche « Titre inconnu » (lire ce que joue Windows
  exige une API native supplémentaire ; les boutons ⏯⏮⏭ fonctionnent)
- Le flou **acrylic** dépend de la version de Windows / pilote : si l'effet
  est refusé, le fond reste simplement semi-transparent
- L'étagère est vidée à la fermeture (session en cours)
