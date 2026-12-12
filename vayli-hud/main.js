// ============================================================
// Vayli-HUD - Processus principal (main.js)
// Gere la fenetre sans bordure, transparente, always-on-top,
// le raccourci global Ctrl+Espace, le presse-papiers, les
// touches medias et l'ouverture d'applications.
// ============================================================
const { app, BrowserWindow, ipcMain, globalShortcut, screen, clipboard } = require('electron');
const { execFile } = require('child_process');
const path = require('path');

// ---- Dimensions (px) : pilule reduite / tiroir deploye ----
const COMPACT = { width: 220, height: 36 };
const EXPANDED = { width: 540, height: 190 };

let win = null;
let animTimer = null;
let winVisible = false;      // le tiroir est-il deploye ?
let clipboardTimer = null;
let clipHistory = [];        // 5 derniers textes copies
let lastClip = '';

// ------------------------------------------------------------
// COMMANDES VOCALES -> APPLICATIONS (personnalise ici !)
// Le renderer envoie le nom, on lance le programme Windows.
// ------------------------------------------------------------
const APPS = {
  'calculatrice': 'calc.exe',
  'bloc-notes': 'notepad.exe',
  'paint': 'mspaint.exe',
  'explorateur': 'explorer.exe',
  'chrome': 'chrome.exe',
  'spotify': 'spotify.exe'
};

// Ouvre une application par son nom (voir APPS ci-dessus)
function openApp(name) {
  const exe = APPS[name] || name; // nom inconnu => tente direct
  execFile('cmd.exe', ['/c', 'start', '', exe], { windowsVerbatimArguments: true }, () => {});
}

// Ouvre une URL dans le navigateur par defaut
function openUrl(url) {
  execFile('cmd.exe', ['/c', 'start', '', url], { windowsVerbatimArguments: true }, () => {});
}

// ------------------------------------------------------------
// TOUCHES MEDIA : envoie un evenement clavier Windows virtuel
// (VK_MEDIA_PLAY_PAUSE etc.) via PowerShell + keybd_event.
// Sans dependance native : fonctionne avec Spotify, VLC, etc.
// ------------------------------------------------------------
const VK = {
  prev: 0xB1,    // piste precedente
  play: 0xB3,    // lecture / pause
  next: 0xB2,    // piste suivante
  mute: 0xAD,    // muet
  voldown: 0xAE, // volume -
  volup: 0xAF    // volume +
};

function mediaKey(name) {
  const code = VK[name];
  if (!code) return;
  const ps =
    "Add-Type -MemberDefinition '[DllImport(\"user32.dll\")] " +
    "public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);' " +
    `-Name U -Namespace W; [W.U]::keybd_event(${code},0,0,0); [W.U]::keybd_event(${code},0,2,0);`;
  execFile('powershell.exe', ['-NoProfile', '-Command', ps], () => {});
}

// ------------------------------------------------------------
// ANIMATION : redimensionnement fluide ancre en haut au centre
// (easing easeOutCubic, ~260 ms, sensation "spring")
// ------------------------------------------------------------
function animateTo(target) {
  if (!win) return;
  const disp = screen.getPrimaryDisplay();
  const wa = disp.workArea;
  const start = win.getBounds();
  const t0 = Date.now();
  const dur = 260;
  clearInterval(animTimer);
  animTimer = setInterval(() => {
    const p = Math.min(1, (Date.now() - t0) / dur);
    const k = 1 - Math.pow(1 - p, 3);
    const w = Math.round(start.width + (target.width - start.width) * k);
    const h = Math.round(start.height + (target.height - start.height) * k);
    win.setBounds({
      x: Math.round(wa.x + (wa.width - w) / 2),
      y: wa.y,
      width: w,
      height: h
    });
    if (p >= 1) clearInterval(animTimer);
  }, 16);
}

// Recale l'encoche en haut au centre (changement de resolution...)
function anchorTop() {
  if (!win) return;
  const wa = screen.getPrimaryDisplay().workArea;
  const b = win.getBounds();
  win.setPosition(Math.round(wa.x + (wa.width - b.width) / 2), wa.y);
}

// ------------------------------------------------------------
// PRESSION-PAPIERS : sondage leger (1 s) UNIQUEMENT quand le
// tiroir est ouvert -> CPU/RAM quasi nuls en arriere-plan.
// ------------------------------------------------------------
function startClipboardPoll() {
  stopClipboardPoll();
  clipboardTimer = setInterval(() => {
    const txt = clipboard.readText().trim();
    if (txt && txt !== lastClip) {
      lastClip = txt;
      clipHistory = [txt, ...clipHistory.filter(t => t !== txt)].slice(0, 5);
      if (win) win.webContents.send('vayli/clipboard', clipHistory);
    }
  }, 1000);
}
function stopClipboardPoll() {
  if (clipboardTimer) { clearInterval(clipboardTimer); clipboardTimer = null; }
}

// ------------------------------------------------------------
// FENETRE
// ------------------------------------------------------------
function createWindow() {
  const wa = screen.getPrimaryDisplay().workArea;
  win = new BrowserWindow({
    ...EXPANDED,
    x: Math.round(wa.x + (wa.width - EXPANDED.width) / 2),
    y: wa.y,
    frame: false,                // aucune barre Windows
    transparent: true,           // fond transparent (CSS dessine la pilule)
    alwaysOnTop: true,
    skipTaskbar: true,           // pas dans la barre des taches
    resizable: false,
    hasShadow: false,
    fullscreenable: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    }
  });
  win.setAlwaysOnTop(true, 'screen-saver');
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });

  // Autorise le micro (onde sonore + dictee) sans boite de demande
  win.webContents.session.setPermissionRequestHandler((wc, permission, cb) => {
    cb(permission === 'media');
  });

  win.loadFile('index.html');
  // Demarre en mode pilule
  win.setBounds({ ...COMPACT, x: Math.round(wa.x + (wa.width - COMPACT.width) / 2), y: wa.y });
}

// ------------------------------------------------------------
// IPC : pont avec l'interface (renderer.js)
// ------------------------------------------------------------
ipcMain.handle('vayli/resize', (_e, s) => animateTo(s));
ipcMain.handle('vayli/open-app', (_e, name) => openApp(name));
ipcMain.handle('vayli/open-url', (_e, url) => openUrl(url));
ipcMain.handle('vayli/media', (_e, name) => mediaKey(name));
ipcMain.handle('vayli/quit', () => app.quit());

ipcMain.on('vayli/visible', (_e, v) => {
  winVisible = !!v;
  if (winVisible) { startClipboardPoll(); if (win) win.webContents.send('vayli/clipboard', clipHistory); }
  else stopClipboardPoll();
});

ipcMain.on('vayli/clipboard:set', (_e, txt) => clipboard.writeText(String(txt || '')));

// ------------------------------------------------------------
// CYCLE DE VIE
// ------------------------------------------------------------
const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => { if (win) { win.show(); win.focus(); } });

  app.whenReady().then(() => {
    createWindow();
    // Raccourci global : Ctrl + Espace -> deployer / replier
    globalShortcut.register('Control+Space', () => {
      if (win) win.webContents.send('vayli/toggle');
    });
    // Suit les changements d'ecran (resolution, ecran branché...)
    screen.on('display-metrics-changed', anchorTop);
  });

  app.on('window-all-closed', () => app.quit());
}
