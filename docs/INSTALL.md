# Guide d'installation détaillé (Windows 10/11)

Ce guide est écrit pour un débutant. Suivez les étapes dans l'ordre et
copiez-collez les commandes exactes.

## Étape 1 — Vérifier Python

Ouvrez l'invite de commandes (touche Windows → tapez `cmd` → Entrée) :

```bat
python --version
```

Vous devez voir `Python 3.10.x` à `3.13.x`. Sinon, installez Python depuis
[python.org/downloads](https://www.python.org/downloads/) en cochant
**« Add python.exe to PATH »** sur le premier écran.

## Étape 2 — Ouvrir le dossier du projet

```bat
cd "%USERPROFILE%\Documents\NOVA_DESK"
```

(Adaptez le chemin à l'endroit où vous avez placé le dossier.)

## Étape 3 — Créer l'environnement virtuel

```bat
python -m venv .venv
.venv\Scripts\activate
```

Après activation, la ligne de commande commence par `(.venv)`.

## Étape 4 — Installer les dépendances

```bat
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Étape 5 — Lancer l'application

```bat
python main.py
```

- Une petite barre verticale violette apparaît sur l'écran : c'est le **mode compact**.
- Cliquez sur `>` pour développer le panneau complet.
- `Échap` ou le bouton **Réduire** revennent au mode compact.
- L'icône dans la zone de notification (près de l'horloge) permet d'afficher,
  masquer ou quitter NOVA DESK.
- Raccourci global par défaut : **Ctrl+Alt+N** (modifiable dans les Paramètres).

## Étape 6 — Configurer l'assistant IA (optionnel)

1. Paramètres → section **Assistant IA**.
2. Exemples de configuration :
   - **Mistral AI** : URL `https://api.mistral.ai/v1`, modèle
     `mistral-small-latest`, clé obtenue sur console.mistral.ai (offre gratuite
     disponible).
   - **100 % local et hors ligne** : installez [Ollama](https://ollama.com),
     exécutez `ollama pull llama3.2`, puis URL `http://localhost:11434/v1`,
     modèle `llama3.2`, clé API : laissez vide ou mettez `ollama`.
3. Enregistrez. La clé est chiffrée par Windows (DPAPI).

## Étape 7 — Transfert téléphone → PC

1. Téléphone et PC sur le **même Wi-Fi**.
2. Module **Transfert** → « Démarrer une session ».
3. Sur le téléphone, scannez le QR code (ou ouvrez l'adresse affichée).
4. Saisissez le code à 6 chiffres affiché dans NOVA DESK.
5. Envoyez vos fichiers. Ils arrivent dans
   `%LOCALAPPDATA%\NovaDesk\transfers\received`.
6. La session expire automatiquement (15 min par défaut) ou via « Arrêter ».

## Étape 8 — Démarrage automatique avec Windows

Paramètres → « Démarrer NOVA DESK avec Windows ». La case crée une entrée dans
le registre utilisateur (HKCU\...\Run) : aucun droit administrateur requis.

## Désinstallation

Supprimez simplement le dossier du programme. Les données personnelles sont
dans `%LOCALAPPDATA%\NovaDesk` — supprimez ce dossier pour tout effacer.
