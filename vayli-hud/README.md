# Vayli-HUD

Encoche flottante façon **Dynamic Island** pour Windows 10/11, inspirée de Vayli :
une pilule noire semi-transparente collée en haut au centre de l'écran, toujours
au premier plan, qui s'ouvre sur un tiroir d'outils.

**Technologies : Electron (HTML / CSS / JavaScript). Aucune autre dépendance.**

## Fonctionnalités

- Pilule compacte 220×36 : onde sonore, horloge, indicateur micro
- Tiroir 540×190 au survol / clic / **Ctrl+Espace** : animation ressort
- Onde sonore temps réel du micro (dégradé cyan → violet → magenta)
- Assistant vocal : dictee en direct + commandes ("ouvre calculatrice", "cherche chats...")
- Historique presse-papiers (5 derniers textes, clic pour recoller)
- Contrôles musique : précédent / play-pause / suivant / muet
- Minuteur rapide 1 / 5 / 25 min (décompte visible dans la pilule)
- Notes express avec sauvegarde automatique
- Étagère à fichiers par glisser-déposer
- Consommation minimale en arrière-plan (micro auto-coupé, presse-papiers
  sondé uniquement quand le tiroir est ouvert)

## Installation (Windows)

1. Installer **Node.js LTS** : https://nodejs.org (suivant, suivant, terminer)
2. Ouvrir PowerShell **dans ce dossier** `vayli-hud`, puis :

```powershell
npm install
npm start
```

## Personnaliser les commandes vocales

- `renderer.js` → fonction `handleCommand()` : ajouter tes propres commandes
- `main.js` → objet `APPS` : associer un nom vocal à un exécutable Windows

## Limites connues (honnêtes)

- La **dictée vocale** utilise le service vocal de Chromium → nécessite Internet
- Les boutons musique envoient des **touches média Windows** (fonctionne avec
  Spotify, VLC...) mais le *titre* du morceau ne peut pas être affiché sans
  module natif supplémentaire
- L'historique presse-papiers ne garde que le **texte** (pas les images)
- L'étagère à fichiers est vide au redémarrage (session en cours uniquement)

## Créer le .exe (plus tard)

```powershell
npm install --save-dev electron-builder
npx electron-builder --win portable
```
