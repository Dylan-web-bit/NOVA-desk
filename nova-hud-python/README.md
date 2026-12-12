# NOVA HUD (Python / PySide6)

Encoche "Dynamic Island" pour Windows 10 / 11, inspiree de Vayli :
une petite encoche noire **150 x 38** collee en haut au centre de l'ecran
avec deux **yeux felins** vert/cyan qui clignent et pulsent avec ta voix.
Au survol (ou **Ctrl + Espace**), elle s'ouvre en animation vers un
tiroir **720 x 340** avec 6 onglets.

## Installation (Windows, PowerShell)

```powershell
cd nova-hud-python
python -m venv .venv
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned   # une seule fois, si PowerShell bloque les scripts
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

Quitter : clic droit sur l'encoche -> **Quitter**.

## Structure

```
nova-hud-python/
├── main.py                → point d'entree
├── requirements.txt       → dependances (winrt-* installe seulement sous Windows, pre-compile)
└── nova/
    ├── hud_window.py      → fenetre sans bordure, always-on-top, halo, Epingler, parametres
    ├── theme.py           → palette OLED + style QSS global
    ├── eyes_widget.py     → yeux felins (clignement aleatoire, pulsation vocale, pause())
    ├── voice.py           → dictation fr-FR, onde sonore, commandes, micro auto-off apres 120 s
    ├── drawer.py          → tiroir 680x310 : header + 6 onglets + dock d'icones
    ├── budget_manager.py  → budget du jour, JSON local, reset auto a minuit
    ├── win_tools.py       → SMTC winrt, touches medias, psutil, Open-Meteo, hotkey global
    └── widgets_extra.py   → Sparkline (courbes CPU/RAM)
```

## Palette

| Role | Couleur |
|---|---|
| Fond OLED | `#0A0A0C` |
| Cartes | `#141418` |
| Bordures | `#242429` |
| Accent neon cyan/emeraude | `#38E8B0` |
| Actif / alerte | `#FF6B2B` |
| Inactif | `#8E8E93` |

## Les 6 onglets (dock du bas)

1. **Home & Meteo** : horloge grand format, date, meteo Open-Meteo
   (gratuite, **sans cle API**), min/max, ville configurable dans Parametres.
2. **Performance PC** : CPU %, RAM en Go utilises/total, disque, temperature
   (si capteur accessible), courbes temps reel, bouton **Jeu / Performance**
   (libere la memoire de travail).
3. **Multimedia** : titre/artiste reels du lecteur Windows actif via
   **SMTC (winrt)**, Precedent / Lecture-Pause / Suivant, volume.
4. **Budget** : budget du jour / entree d'argent, champ depense, courbe
   temps reel (monte/descend), % restant, total depense, historique.
   Sauvegarde : `%LOCALAPPDATA%\NovaHud\budget_data.json` (ex : 50 000 Ar).
5. **Etagere** : glisser-deposer de fichiers DEPUIS l'explorateur ET
   vers une autre application, ouverture d'un clic / double-clic.
6. **Assistant vocal** : onde sonore cyan/emeraude, transcription fr-FR,
   commandes : "ouvre chrome", "quel est mon budget restant ?", "mets pause",
   "monte le volume", "cherche python tutoriel", "quelle heure est-il ?".

## Performance en jeu (garantie par conception)

- Encoche reduite : **tout est arrete** (animations des yeux, onde vocale,
  sonde psutil, micro). Boucle CPU = 0. Aucun timer actif.
- Micro : flux ferme automatiquement apres **120 s de silence** (`wake()` le relance).
- Les controls medias passent par les touches multimedia Windows (instantanes).

## Limites honnetes

- La **dictation vocale** utilise l'API Google via SpeechRecognition → Internet requis.
- **SMTC** (titre musique reel) necessite les paquets `winrt-*`, donc Windows uniquement ;
  sans lui, les boutons marchent quand meme via les touches medias.
- La **temperature** CPU depend des capteurs de ta carte mere ; souvent
  inaccessible sans driver (Core Temp, HWiNFO...). Le reste fonctionne.
- Le bouton **Jeu / Performance** est plus efficace lance en administrateur.
- La meteo demande une connexion Internet (Open-Meteo, sans inscription).
