# NOVA DESK

**NOVA DESK** est un centre de contrôle intelligent pour Windows 10/11 : un
panneau flottant toujours accessible qui regroupe vos notes, un minuteur, les
statistiques de votre PC, des commandes système et multimédia, un assistant IA
et un transfert de fichiers sécurisé entre votre téléphone et votre PC.

Inspiré du concept de Vayli, avec une identité, une architecture et des
fonctionnalités qui lui sont propres.

---

## Fonctionnalités

| Module | Description | État |
|---|---|---|
| Notes | Création, édition, suppression, recherche, catégories, sauvegarde automatique persistante (SQLite) | ✅ Terminé et testé |
| Minuteur | Démarrage, pause, reprise, réinitialisation, présélections, notification à la fin | ✅ Terminé et testé |
| Statistiques | CPU, RAM, stockage, batterie, réseau, températures (si capteurs accessibles), mini-graphes temps réel | ✅ Terminé et testé |
| Contrôle PC | Volume, luminosité (si matériel compatible), batterie, interfaces réseau, raccourcis ms-settings, actions d'alimentation **avec confirmation obligatoire** | ✅ Terminé |
| Multimédia | Lecture/pause, piste suivante/précédente, volume, muet — fonctionne avec tout lecteur écoutant les touches multimédia Windows (Spotify, VLC, navigateurs…) | ✅ Terminé |
| Assistant IA | API compatible OpenAI/Mistral/Ollama, historique de conversation persistant, outils locaux (stats PC, création de notes), **confirmation avant action sensible**, clé API chiffrée via DPAPI | ✅ Terminé (nécessite une clé API configurée) |
| Transfert téléphone-PC | Serveur local à la demande, QR code, code temporaire à 6 chiffres, expiration de session, limite de taille, noms de fichiers validés, téléchargement PC→téléphone | ✅ Terminé et testé |
| Interface | Panneau flottant compact/développé, glissable, toujours au-dessus, icône de notification, raccourci global configurable, thème sombre/clair + accent personnalisé, démarrage avec Windows désactivable | ✅ Terminé |

Fonctionnalités volontairement dégradées hors Windows ou si le matériel ne le
permet pas : niveau de volume exact (pycaw), luminosité (screen-brightness-control),
températures. Rien ne plante : le module affiche « non disponible ».

---

## Installation (Windows 10/11)

### 1. Prérequis

- Python 3.10 à 3.13 installé ([python.org](https://www.python.org/downloads/)) —
  cochez **« Add Python to PATH »** à l'installation.
- Aucun droit administrateur nécessaire.

### 2. Récupérer le projet et installer les dépendances

Ouvrez une invite de commandes dans le dossier du projet puis :

```bat
cd NOVA_DESK
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Lancer NOVA DESK

```bat
python main.py
```

Le panneau compact apparaît sur le bord de l'écran. Cliquez sur `>` ou sur une
lettre pour l'ouvrir, bouton **Réduire** (ou touche `Échap`) pour le replier.
L'icône dans la zone de notification permet d'afficher/masquer et de quitter.

### 4. Configurer l'assistant IA

1. Ouvrez les **Paramètres** (bouton `C` du panneau compact → onglet Assistant IA, ou via le menu de l'icône de notification).
2. Renseignez l'URL de base, le modèle et votre clé API, par exemple :
   - Mistral : `https://api.mistral.ai/v1` + modèle `mistral-small-latest`
   - Ollama (100 % local, hors ligne) : `http://localhost:11434/v1` + modèle téléchargé
3. La clé est **chiffrée avec DPAPI** et liée à votre compte Windows. Elle
   n'apparaît jamais en clair dans les fichiers ou le code source.

---

## Créer l'exécutable .exe et l'installateur

```bat
.venv\Scripts\activate
pip install pyinstaller

:: 1) Exécutable
pyinstaller packaging\nova_desk.spec --noconfirm
:: Résultat : dist\NOVA-Desk\NOVA-Desk.exe

:: 2) Installateur Windows (optionnel)
::    Installez Inno Setup 6 : https://jrsoftware.org/isdl.php
::    Puis ouvrez packaging\nova_desk.iss avec Inno Setup et cliquez sur "Compile".
::    Résultat : dist\installer\NOVA-Desk-Setup-0.1.0.exe
```

---

## Tests

```bat
python -m pytest tests/ -q
```

- `tests/test_core.py` : paramètres, notes (CRUD + recherche + catégories), sécurité des noms de fichiers, service de transfert.
- `tests/test_transfer_api.py` : authentification par code, expiration de session, upload, limite de taille, rejet des noms dangereux, téléchargement.
- `tests/test_app_smoke.py` : l'application entière démarre avec tous ses modules.

---

## Sécurité — ce qui est garanti

- Aucun accès public par défaut : le serveur de transfert n'existe pas tant que
  vous n'avez pas cliqué sur « Démarrer une session », il expire
  automatiquement (15 min par défaut) et exige le code à 6 chiffres affiché à l'écran.
- Taille maximale et noms de fichiers validés (traversées de répertoires bloquées).
- Aucune action d'alimentation (arrêt/redémarrage) ni modification du volume via
  l'IA sans **confirmation explicite**.
- Clé API chiffrée (DPAPI), jamais dans le code ni dans un fichier lisible.
- Les données restent locales : `%LOCALAPPDATA%\NovaDesk` (base SQLite,
  paramètres, journaux, fichiers reçus).

## Structure du projet

```
NOVA_DESK/
├── main.py                  Point d'entrée
├── requirements.txt
├── config/                  Paramètres par défaut
├── assets/                  Icône
├── packaging/               Spec PyInstaller + script Inno Setup
├── docs/                    Guides d'installation et d'utilisation
├── tests/                   Tests pytest
└── novadesk/
    ├── app.py               Assemblage de l'application
    ├── core/                Paramètres, journaux, erreurs, chemins
    ├── database/            SQLite (notes, conversations IA)
    ├── security/            Clé API chiffrée, barrière de confirmation
    ├── services/            Icône de notification, raccourcis globaux, autostart
    ├── ui/                  Thème, panneau flottant, pages des modules
    └── modules/
        ├── notes/  timer/  system_stats/  system_control/
        ├── media_controls/  ai_assistant/  file_transfer/
```

## Journalisation

Les incidents sont consignés dans `%LOCALAPPDATA%\NovaDesk\logs\novadesk.log`
(rotation automatique). L'application ne se ferme jamais brutalement : les
erreurs inattendues sont capturées, journalisées et signalées par notification.
