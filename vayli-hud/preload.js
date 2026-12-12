// ============================================================
// Vayli-HUD - preload.js
// Expose une API securisee "window.vayli" au renderer,
// sans jamais donner access a Node.js directement.
// ============================================================
const { contextBridge, ipcRenderer, webUtils } = require('electron');

contextBridge.exposeInMainWorld('vayli', {
  // Redimensionne la fenetre (pilule <-> tiroir)
  resize: (w, h) => ipcRenderer.invoke('vayli/resize', { width: w, height: h }),
  // Signale si le tiroir est ouvert (pour le sondage presse-papiers)
  visible: (v) => ipcRenderer.send('vayli/visible', v),
  // Ouvre une application / une URL
  openApp: (name) => ipcRenderer.invoke('vayli/open-app', name),
  openUrl: (url) => ipcRenderer.invoke('vayli/open-url', url),
  // Touches medias : 'prev' | 'play' | 'next' | 'mute' | 'voldown' | 'volup'
  media: (name) => ipcRenderer.invoke('vayli/media', name),
  // Presse-papiers
  onClipboard: (cb) => ipcRenderer.on('vayli/clipboard', (_e, list) => cb(list)),
  setClipboard: (txt) => ipcRenderer.send('vayli/clipboard:set', txt),
  // Quitter l'application
  quit: () => ipcRenderer.invoke('vayli/quit'),
  // Raccourci global Ctrl+Espace
  onToggle: (cb) => ipcRenderer.on('vayli/toggle', () => cb()),
  // Chemin disque d'un fichier depose en glisser-deposer
  pathForFile: (file) => webUtils.getPathForFile(file)
});
