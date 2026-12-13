# NOVA HUD — Desktop Island

Assistant de bureau Windows façon **Dynamic Island** : un **point minimal
24×12 px** (point bleu #38BDF8 avec double lueur) collé tout en haut au
centre de l'écran. **Au survol, au clic** (ou **Ctrl+Espace**) il s'ouvre en
tiroir **560×288 px** collé au bord supérieur, avec 6 modules.

> Copie fidèle de la maquette HTML `nova_hud_assistant_de_bureau_interactif.html`
> ("NOVA HUD - Desktop Island", version point minimal) : pilule fond #05070C,
> bord `rgba(56,189,248,0.55)` (survol #38BDF8, glow 0.45→0.7), tiroir bord
> `rgba(255,255,255,0.14)` coins bas 18px, cartes 13px, animation 240 ms.

## Lancement rapide (recommandé)

Double-clique sur **`lancer.bat`** (à la racine du dépôt, à côté du dossier
`nova-hud-python`) : il détecte le bon chemin, crée l'environnement virtuel,
installe les dépendances au premier lancement puis démarre NOVA HUD —
**le terminal se ferme automatiquement** (lancement via `pythonw.exe`, sans
fenêtre noire ; si NOVA n'arrive pas à démarrer, le bat repasse en mode
diagnostic avec la console pour afficher l'erreur).

## Installation manuelle (Windows 10/11, Python 3.10+)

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

- **Survol de l'encoche** (ouverture dynamique), **clic** ou **Ctrl+Espace** :
  ouvrir / réduire.
- **Souris qui sort** du tiroir : repli automatique après **0,2 s**
  (sauf si épinglé).
- **📌 Épingler** (header) : garde le tiroir ouvert.
- **✕ Fermer** (header) : réduit en point noir.
- **Clic droit sur l'encoche** : menu (Ouvrir, Paramètres ville/devise, Quitter).
- Quand l'encoche est réduite, **tout est en pause** (stats, micro,
  animations) → 0 % de CPU en jeu.


## Les 6 onglets (dock rond en bas)

1. **Home** — HEURE LOCALE (horloge mono 24px, badge ACTIF, rappel
   Ctrl+Espace) + **MÉTÉO** : ville (Tananarive par défaut), boutons rapides
   **TNR / PAR / TYO** qui rechargent la vraie météo Open-Meteo (gratuit,
   sans clé), température en orange, Min/Max + Humidité.
2. **Système** — header **⚙ SYSTEM** + "Zéro Lag" orange, 3 **anneaux
   circulaires 48px** CPU / RAM / DISK (remplissage conique orange #FF6B2B,
   % au centre en mono), footer **Mémoire vive** (Go utilisés / total,
   psutil), interrupteur **Optimisation** et bouton **⚡ Libérer RAM** (vide
   réellement les pages de travail des processus, via EmptyWorkingSet).
3. **Média** — **LECTEUR WINDOWS** : titre/artiste/progression du lecteur
   Windows actif (SMTC), 5 chips **Lecteur Multimédia / VLC / YouTube /
   Spotify / Autre**, icône ♪, bouton **+ Audio** (lit un fichier audio/vidéo
   local via QMediaPlayer), barre cliquable, boutons **rétro**
   `|<< PRÉC / || PAUSE / ▶ LECTURE / SUIV >>|`, label **VOL** bleu (MUTE
   orange à 0 %), bips rétro de la maquette.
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
   tag d'action (BUDGET / MÉDIA / SYSTÈME / MÉTÉO / CHLOÉ / PENNY), champ texte
   Entrée pour commander.

## Chloé dans NOVA (assistant IA local, optionnel)

L'onglet NOVA peut répondre avec **ton bot Chloé** (mêmes comportements DM
et de scénario que ton `BOT.py`) en passant par **ton modèle Ollama local** —
sans Discord, sans modifier ton bot :

1. Récupère le modèle : lance Ollama (appli ou `ollama serve`). Ton bot
   utilise déjà le modèle, donc rien à télécharger.
2. Importe une seule fois les personas depuis ton bot :

   ```powershell
   cd nova-hud-python
   python importer_chloe.py "C:\chemin\vers\BOT.py"
   ```

   Ça écrit `%LOCALAPPDATA%\NovaHud\chloe.json` (modèle + serveur) et
   `chloe_personas.json` (prompt DM Chloé, prompt scénario Penny, rappels
   et réponses de secours). **Tes prompts restent sur ton PC** — rien n'est
   copié dans ce dépôt.
3. Relance NOVA : la ligne **Chloé : prête (Ollama local)** apparaît.
   Boutons **DM / SCÉNARIO** pour choisir la persona (Chloé = DM, Penny =
   scénario). Les préfixes du bot marchent : `$ + = & !` en mode DM.

Comportement :

- Les **commandes PC** (budget, pause, suivant, précédent, CPU/RAM, météo)
  restent gérées en local, même quand Chloé est active.
- Tout le reste part à **Chloé** (réponse dans le même cadre, tag **CHLOÉ**
  ou **PENNY**, 10–60 s selon ton GPU/CPU, la barre d'entrée reste utilisable).
- **Ollama éteint ?** NOVA affiche « Chloé hors ligne » et garde ses
  réponses locales. Aucun blocage.
- L'historique de conversation est sauvegardé localement dans
  `%LOCALAPPDATA%\NovaHud\chloe_history.json` (40 derniers échanges par
  mode) — il ne quitte jamais ton PC.
- Le bot Discord d'origine continue de fonctionner exactement comme avant.


## Structure

```
nova-hud-python/
├── main.py                → point d'entrée
├── requirements.txt       → PySide6, psutil, sounddevice, numpy,
│                            SpeechRecognition, requests (+ winrt-* sur Windows)
├── README.md
└── nova/
    ├── hud_window.py      → point minimal 24×12 <-> tiroir 560×288 collé au
    │                        bord haut, ouverture au survol/clic, animation
    │                        240 ms, Ctrl+Espace global, épingler
    ├── theme.py           → palette + QSS (Desktop Island v4, boutons rétro)
    ├── eyes_widget.py     → logo 2 points bleus du header (anciens yeux)
    ├── voice.py           → dictée fr-FR, niveau micro, onde sonore
    ├── drawer.py          → header, 6 onglets, courbe budget, dock d'icônes
    ├── budget_manager.py  → points + journal, JSON %LOCALAPPDATA%/NovaHud
    └── win_tools.py       → psutil, SMTC/média, météo Open-Meteo, hotkey
```

## Limites honnêtes

- Les boutons **VLC / YouTube / Spotify / Autre** de l'onglet média sont des
  sélecteurs visuels : le titre réel vient du lecteur Windows actif (SMTC).
- **+ Audio** lit vraiment le fichier choisi (QMediaPlayer de PySide6,
  codecs Windows) ; si QtMultimedia est absent, le titre s'affiche sans son.
- Le clic sur la barre de progression déplace l'affichage (et le recul réel
  pour un fichier local) : pour le lecteur SMTC le recul réel dépend du
  lecteur (non supporté par SMTC).
- Les taux de conversion **4 650 Ar/$ et 5 050 Ar/€ sont fixes** dans le
  code (comme la maquette) : ils ne suivent pas le cours du jour.
- La voix utilise l'API Google (gratuite) → nécessite Internet ; les autres
  onglets marchent hors ligne (la météo a besoin du réseau).
- Le volume utilise les touches multimédia Windows (pas par application).
