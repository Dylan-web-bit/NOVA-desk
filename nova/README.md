# NOVA — encoche flottante à yeux vivants (Dynamic Island, style Vayli)

Assistant de bureau pour Windows 10/11 : une **encoche noire (#08080A) collée en
haut au centre de l'écran**, toujours au premier plan, avec **deux yeux
cyan/émeraude (#00F5D4) qui clignent, suivent le curseur et brillent quand NOVA
écoute**. Au survol, au clic ou avec **Ctrl+Espace**, elle s'ouvre en
**panneau 720×320 (coins 28px)** avec 7 onglets.

## Palette exacte

| Élément | Couleur |
|---|---|
| Fond | `#08080A` |
| Cartes | `#121215` |
| Bordures | `#222226` |
| Texte | `#FFFFFF` |
| Accent assistant | `#00F5D4` |
| Interrupteurs actifs / alertes | `#FF6B2B` |

## Les 7 onglets (dock en bas, onglet actif = cercle blanc)

1. **Home** — horloge, date, résumé météo + système + batterie
2. **Météo** — température, description, humidité, vent, min/max, ville au choix
   (Open-Meteo, gratuit, **sans clé API**)
3. **Performance** — jauges + courbes CPU/RAM/Disque/Température, bouton
   **Jeu / Boost** (vide les pages de travail des processus, sans danger)
4. **Musique** — pochette, titre, ⏮ ⏯ ⏭ 🔉 🔊 (touches média Windows :
   Spotify, VLC…) — le vrai titre exige un module natif, affiché honnêtement
5. **Budget** — budget du jour, dépenses, solde calculé, graphique en barres ;
   sauvegardé dans `%LOCALAPPDATA%\NOVA\storage.json`
6. **Étagère** — glisser-déposer de fichiers, ouverture en 1 clic
7. **NOVA Voix** — onde sonore du micro, transcription fr-FR en direct,
   commandes : « ouvre calculatrice », « cherche chats », « quelle heure »

## Structure

```
nova/
├── main.py               point d'entrée
├── requirements.txt
└── nova_app/
    ├── notch.py          fenêtre : double état, animation, en-tête, dock
    ├── eyes.py           yeux : clignement, suivi curseur, onde lumineuse
    ├── theme.py          palette + QSS
    ├── widgets.py        Sparkline (courbes), Card, PulseBar (onde micro)
    ├── stats_worker.py   psutil : CPU/RAM/disque/température/batterie (1 s)
    ├── weather.py        Open-Meteo (ville → prévisions), sans clé API
    ├── voice.py          dictée + commandes (APPS, handle_command)
    ├── mic_level.py      niveau micro (uniquement panneau ouvert)
    ├── media_keys.py     touches média ctypes + boost RAM
    ├── hotkey.py         Ctrl+Espace global
    ├── storage.py        persistance JSON
    └── tabs/             home, weather, perf, media, budget, shelf, voice
```

## Installation (Windows)

```powershell
cd nova
..\.venv\Scripts\Activate.ps1        # venv de NOVA DESK, ou crée le tien
pip install -r requirements.txt
python main.py
```

## Utilisation

- **Survol** de l'encoche ou **Ctrl+Espace** → panneau 720×320
- Souris qui part / **Échap** / bouton **X** → l'encoche se range
- Clic droit sur l'encoche → **Quitter NOVA**
- Bouton **Paramètres** → ville météo
- **Personnaliser les commandes vocales** : `nova_app/voice.py` → `APPS` et
  `handle_command()`

## Performance (exigence : ne jamais ralentir un jeu)

- En mode pilule : **aucune capture micro**, aucun sondage — quelques timers légers
- Micro démarré seulement panneau ouvert, coupé au repli
- Statistiques : 1 thread psutil, 1 mesure/seconde
- Dictée dans un thread séparé, interface jamais bloquée
- Fenêtre `Qt.Tool` : ni barre des tâches, ni Alt+Tab

## Limites honnêtes

- **Dictée** : service Google → Internet requis ; l'onde et les commandes
  tapées fonctionnent hors ligne
- **Titre/pochette musicaux** : Windows ne les expose pas sans module natif
  (les boutons pilotent bien le lecteur actif)
- **Température** : capteurs souvent inaccessibles sous Windows sans driver
  (affiché « capteur non accessible »)
- **Boost** : effet maximal en lançant NOVA en administrateur
