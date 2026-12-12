# NOVA HUD — Desktop Island

Assistant de bureau Windows façon **Dynamic Island** : une petite encoche
**82×28 px** collée tout en haut au centre de l'écran, avec deux yeux ronds
bleu néon qui clignent. **Au clic** (ou **Ctrl+Espace**) elle s'ouvre en
tiroir **620×292 px** collé au bord supérieur, avec 6 modules.

> Copie fidèle de la maquette HTML `nova_hud_assistant_de_bureau_interactif.html`
> ("NOVA HUD - Desktop Island") : yeux 13×11 dégradé #E0F2FE→#38BDF8→#0284C7,
> pupilles #031525, encoche bord `rgba(56,189,248,0.28)`, tiroir bord
> `rgba(255,255,255,0.14)` coins bas 18px, cartes 13px, animation 240 ms.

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

- **Clic sur l'encoche** ou **Ctrl+Espace** : ouvrir / réduire
  (le survol seul n'ouvre pas : il arrête juste le repli auto).
- **Souris qui sort** du tiroir : repli automatique après **0,2 s**
  (sauf si épinglé).
- **📌 Épingler** (header) : garde le tiroir ouvert.
- **✕ Fermer** (header) : réduit en encoche.
- **Clic droit sur l'encoche** : menu (Ouvrir, Paramètres ville/devise, Quitter).
- Quand l'encoche est réduite, **tout est en pause** (stats, micro,
  animations) → 0 % de CPU en jeu.


## Les 6 onglets (dock rond en bas)

1. **Home** — HEURE LOCALE (horloge mono 24px, badge ACTIF, rappel
   Ctrl+Espace) + **MÉTÉO** : ville (Tananarive par défaut), boutons rapides
   **TNR / PAR / TYO** qui rechargent la vraie météo Open-Meteo (gratuit,
   sans clé), température en orange, Min/Max + Humidité.
2. **Système** — barres **CPU bleu / RAM orange / GPU-Disque vert** (psutil,
   température quand disponible), badge "Zéro Lag", interrupteur
   **Optimisation** et bouton **⚡ Libérer RAM** (vide réellement les pages
   de travail des processus, via EmptyWorkingSet).
3. **Média** — LECTEUR WINDOWS UNIVERSEL : titre/artiste/progression du
   lecteur Windows actif (SMTC), chips **Lecteur Multimédia / VLC / YouTube /
   Spotify**, barre cliquable, boutons ronds ⏮ Pause ⏭, volume.
4. **Budget** — saisie **+ Budget / Entrée** et **- Prix / Dépense**
   (validation par Entrée), sélecteur **Ar / $ / €** (valeurs stockées en
   Ariary : 4 650 Ar = 1 $, 5 050 Ar = 1 €), **courbe interactive** :
   clic gauche = détail d'un point, **clic droit sur 2 points = comparaison**
   (Augmentation/Diminution), badge En hausse / En baisse, Reset,
   sauvegarde JSON locale (reset auto chaque jour).
5. **Étagère** — glisser-déposer (ou **+ Ajouter**), grille 3 colonnes,
   clic = ouvrir, × = retirer, **Vider**.
6. **NOVA** — bouton **Micro Actif / Micro Coupé**, onde sonore 38 barres
   dégradées bleu→émeraude (cliquer l'onde = dicter en fr-FR), réponse avec
   tag d'action (BUDGET / MÉDIA / SYSTÈME / MÉTÉO / NOVA), champ texte
   Entrée pour commander.


## Structure

```
nova-hud-python/
├── main.py                → point d'entrée
├── requirements.txt       → PySide6, psutil, sounddevice, numpy,
│                            SpeechRecognition, requests (+ winrt-* sur Windows)
├── README.md
└── nova/
    ├── hud_window.py      → encoche 82×28 <-> tiroir 620×292 collé au bord
    │                        haut, ouverture au clic, animation 240 ms,
    │                        Ctrl+Espace global, épingler
    ├── theme.py           → palette + QSS (Desktop Island, cartes 13px)
    ├── eyes_widget.py     → yeux ronds bleu néon (halo + clignement) + logo
    ├── voice.py           → dictée fr-FR, niveau micro, onde sonore
    ├── drawer.py          → header, 6 onglets, courbe budget, dock d'icônes
    ├── budget_manager.py  → points + journal, JSON %LOCALAPPDATA%/NovaHud
    └── win_tools.py       → psutil, SMTC/média, météo Open-Meteo, hotkey
```

## Limites honnêtes

- Les boutons **VLC / YouTube / Spotify** de l'onglet média sont des
  sélecteurs visuels : le titre réel vient du lecteur Windows actif (SMTC).
- Le clic sur la barre de progression déplace l'affichage : le recul réel
  dans la piste dépend du lecteur (non supporté par SMTC).
- Les taux de conversion **4 650 Ar/$ et 5 050 Ar/€ sont fixes** dans le
  code (comme la maquette) : ils ne suivent pas le cours du jour.
- La voix utilise l'API Google (gratuite) → nécessite Internet ; les autres
  onglets marchent hors ligne (la météo a besoin du réseau).
- Le volume utilise les touches multimédia Windows (pas par application).
