# NOVA HUD — Encoche & Suivi Budget Courbe

Assistant de bureau Windows façon **Dynamic Island** : une petite encoche
rétro noir & bleu collée en haut au centre de l'écran, avec deux yeux bleus
qui clignent. Au survol (ou **Ctrl+Espace**) elle s'ouvre en carte flottante
de 680px avec 6 modules.

> Copie fidèle de la maquette HTML `nova_hud_encoche_suivi_budget_courbe.html`
> (thème rétro : dégradé yeux #E0F2FE→#38BDF8→#0284C7, carte #0A0A0C,
> bord #242429, coins 24px, accent budget #38E8B0 / #FF6B2B).

## Installation (Windows 10/11, Python 3.10+)

```powershell
cd nova-hud-python
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

Si PowerShell bloque l'activation du venv :
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` puis réessaie.

## Utilisation

- **Survol** de l'encoche ou **Ctrl+Espace** : ouvrir / réduire.
- **Souris qui sort** de la carte : repli automatique après **0,2 s**.
- **📌 Épingler** (header) : garde la carte ouverte.
- **🎤 micro** (header) : active / coupe l'écoute vocale.
- **Clic droit sur l'encoche** : menu (Ouvrir, Paramètres ville/devise, Quitter).
- Quand l'encoche est réduite, **tout est en pause** (stats, micro,
  animations) → 0 % de CPU en jeu.

## Les 6 onglets (dock rond en bas)

1. **Home & Météo** — horloge HH:MM:SS, date, badge ACTIF ; météo Open-Meteo
   (gratuit, sans clé) avec boutons rapides **TNR / PAR / TYO** qui
   rechargent la vraie météo de la ville, température en orange.
2. **Performance PC** — CPU (vert, GHz), RAM (orange, Go), Stockage (bleu,
   Go) via psutil + bouton **Mode Jeu : ACTIF/NORMAL**.
3. **Lecteur Multimédia** — titre/artiste/progression du lecteur Windows
   (SMTC), ⏮ Pause ⏭, curseur de volume, chips de source.
4. **Statistiques Budget & Argent** — champ **+ Budget** et **- Prix demandé**
   (validation par Entrée), **courbe de suivi** qui monte en vert / descend
   en orange, badge En hausse / En baisse / Stable, journal, devise Ar/€/$,
   sauvegarde JSON locale (reset auto chaque jour).
5. **Étagère à fichiers** — glisser-déposer (ou bouton), clic = ouvrir,
   garde les fichiers sous la main.
6. **Assistant Vocal NOVA** — conversation écrite + dictée fr-FR (bouton
   Parler), onde sonore réactive au micro, commandes : "ouvre chrome",
   "quel est mon budget", "mets pause", "monte le volume", "quelle heure".

## Structure

```
nova-hud-python/
├── main.py                → point d'entrée
├── requirements.txt       → PySide6, psutil, sounddevice, numpy,
│                            SpeechRecognition, requests (+ winrt-* sur Windows)
├── README.md
└── nova/
    ├── hud_window.py      → encoche 56×24 <-> carte flottante 680×390,
    │                        animation 200 ms, Ctrl+Espace global, épingler
    ├── theme.py           → palette + QSS (noir & bleu rétro)
    ├── eyes_widget.py     → yeux rétro rectangulaires bleus + logo header
    ├── voice.py           → dictée fr-FR, niveau micro, onde sonore
    ├── drawer.py          → header, 6 onglets, courbe budget, dock d'icônes
    ├── budget_manager.py  → points + journal, JSON %LOCALAPPDATA%/NovaHud
    └── win_tools.py       → psutil, SMTC/média, météo Open-Meteo, hotkey
```

## Limites honnêtes

- Les boutons **VLC / YouTube / Spotify** de l'onglet média sont des
  sélecteurs visuels : le titre réel vient du lecteur Windows actif (SMTC).
- La voix utilise l'API Google (gratuite) → nécessite Internet ; les autres
  onglets marchent hors ligne (la météo a besoin du réseau).
- Le volume utilise les touches multimédia Windows (pas par application).
