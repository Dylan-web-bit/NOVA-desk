// ============================================================
// Vayli-HUD - renderer.js (logique de l'interface)
// Double etat pilule/tiroir, onde sonore du micro, dictee,
// presse-papiers, medias, minuteur, notes, etagere.
// ============================================================
const { vayli } = window;

const pill = document.getElementById('pill');
const drawer = document.getElementById('drawer');
const clockMini = document.getElementById('clock-mini');
const clockMain = document.getElementById('clock-main');
const micDot = document.getElementById('mic-dot');
const voiceLive = document.getElementById('voice-live');
const voiceInput = document.getElementById('voice-input');

let expanded = false;
let micOn = false;

// ------------------------------------------------------------
// 1. DOUBLE ETAT : pilule <-> tiroir (animation cote main.js)
// ------------------------------------------------------------
function setExpanded(v) {
  expanded = v;
  pill.classList.toggle('hidden', v);
  drawer.classList.toggle('hidden', !v);
  if (v) {
    vayli.resize(540, 190);   // taille du tiroir
    vayli.visible(true);      // active le sondage presse-papiers
  } else {
    vayli.resize(220, 36);    // taille de la pilule
    vayli.visible(false);
  }
}
vayli.onToggle(() => setExpanded(!expanded));

// Ouvre au survol de la pilule, referme quand la souris part
pill.addEventListener('mouseenter', () => setExpanded(true));
drawer.addEventListener('mouseleave', () => setExpanded(false));
pill.addEventListener('click', () => setExpanded(true));

// ------------------------------------------------------------
// 2. HORLOGE
// ------------------------------------------------------------
function tickClock() {
  const t = new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
  clockMini.textContent = t;
  clockMain.textContent = t;
}
tickClock();
setInterval(tickClock, 5000);

// ------------------------------------------------------------
// 3. ONDE SONORE : micro -> AnalyserNode -> barres sur canvas
// Degrade bleu electrique / violet / magenta selon le volume.
// Le micro s'arrete automatiquement apres 90 s de silence
// pour economiser CPU et batterie.
// ------------------------------------------------------------
let audioCtx = null, analyser = null, micStream = null, idleSince = Date.now();

async function startMic() {
  if (micOn) return;
  try {
    micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    audioCtx = new AudioContext();
    const src = audioCtx.createMediaStreamSource(micStream);
    analyser = audioCtx.createAnalyser();
    analyser.fftSize = 64;
    src.connect(analyser);
    micOn = true;
    micDot.classList.add('on');
    idleSince = Date.now();
  } catch (err) {
    voiceLive.textContent = 'Micro refuse : ' + err.message;
  }
}
function stopMic() {
  if (micStream) micStream.getTracks().forEach(t => t.stop());
  if (audioCtx) audioCtx.close();
  micStream = null; analyser = null; micOn = false;
  micDot.classList.remove('on');
}
document.getElementById('mic-btn').addEventListener('click', () => {
  micOn ? stopMic() : startMic();
});

// Dessine les barres de volume sur un canvas
function drawWave(canvas) {
  const ctx = canvas.getContext('2d');
  const W = canvas.width, H = canvas.height;
  ctx.clearRect(0, 0, W, H);
  if (!analyser) {
    ctx.fillStyle = 'rgba(90,100,130,0.5)';   // ligne de repos discrete
    ctx.fillRect(0, H / 2 - 1, W, 2);
    return;
  }
  const data = new Uint8Array(analyser.frequencyBinCount);
  analyser.getByteFrequencyData(data);
  const bars = 24, bw = W / bars;
  const g = ctx.createLinearGradient(0, 0, W, 0);
  g.addColorStop(0, '#00F0FF');    // bleu electrique
  g.addColorStop(0.5, '#8A2BE2');  // violet neon
  g.addColorStop(1, '#FF36E0');    // magenta
  ctx.fillStyle = g;
  for (let i = 0; i < bars; i++) {
    const v = data[Math.floor(i * data.length / bars)] / 255;
    const h = Math.max(2, v * (H - 4));
    ctx.fillRect(i * bw + 1, (H - h) / 2, bw - 2, h);
    if (v > 0.05) idleSince = Date.now();
  }
  if (Date.now() - idleSince > 90000) stopMic(); // auto-extinction micro
}
(function loop() {
  drawWave(document.getElementById('wave-mini'));
  drawWave(document.getElementById('wave-main'));
  requestAnimationFrame(loop);
})();

// ------------------------------------------------------------
// 4. ASSISTANT VOCAL & COMMANDES
// Reconnaissance vocale Chromium (fr-FR) + champ texte.
// => PERSONNALISE TES COMMANDES dans handleCommand() !
// ------------------------------------------------------------
function handleCommand(txt) {
  const t = (txt || '').toLowerCase().trim();
  if (!t) return;
  voiceLive.textContent = '→ ' + txt;

  // "ouvre <appli>"  -> lance l'application Windows
  if (t.startsWith('ouvre ')) {
    const name = t.slice(6).trim();
    vayli.openApp(name);
    voiceLive.textContent = 'Ouverture de ' + name + '...';
    return;
  }
  // "cherche <mots>" -> recherche Google dans le navigateur
  if (t.startsWith('cherche ')) {
    const q = encodeURIComponent(t.slice(8));
    vayli.openUrl('https://www.google.com/search?q=' + q);
    voiceLive.textContent = 'Recherche lancee.';
    return;
  }
  // "quelle heure" -> reponse
  if (t.includes('heure')) {
    voiceLive.textContent = 'Il est ' + clockMain.textContent + '.';
    return;
  }
  voiceLive.textContent = 'Commande inconnue : ' + txt;
}

voiceInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') { handleCommand(voiceInput.value); voiceInput.value = ''; }
});

// Dictee en direct (service vocal de Chromium, necessite Internet)
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SR) {
  const rec = new SR();
  rec.lang = 'fr-FR';
  rec.continuous = true;
  rec.interimResults = true;
  rec.onresult = (ev) => {
    let txt = '';
    for (const r of ev.results) txt += r[0].transcript;
    voiceLive.textContent = txt;
    if (ev.results[ev.results.length - 1].isFinal) handleCommand(txt);
  };
  micDot.addEventListener('dblclick', () => rec.start());
}

// ------------------------------------------------------------
// 5. HISTORIQUE DU PRESSE-PAPIERS (5 derniers, clic = recoller)
// ------------------------------------------------------------
const clipList = document.getElementById('clip-list');
vayli.onClipboard((list) => {
  clipList.innerHTML = '';
  if (!list.length) {
    clipList.innerHTML = '<li class="muted">Rien copie pour l\'instant</li>';
    return;
  }
  list.forEach((txt) => {
    const li = document.createElement('li');
    li.textContent = txt;
    li.title = 'Clic pour recoller (puis Ctrl+V)';
    li.addEventListener('click', () => vayli.setClipboard(txt));
    clipList.appendChild(li);
  });
});

// ------------------------------------------------------------
// 6. CONTROLE MUSIQUE (touches media Windows virtuelles)
// ------------------------------------------------------------
document.querySelectorAll('#media-btns button').forEach((b) => {
  b.addEventListener('click', () => vayli.media(b.dataset.media));
});

// ------------------------------------------------------------
// 7. MINUTEUR RAPIDE (1 / 5 / 25 min)
// ------------------------------------------------------------
let timerEnd = null, timerInt = null;
const timerLeft = document.getElementById('timer-left');
function fmt(s) {
  return String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');
}
document.querySelectorAll('#timer-chips button[data-min]').forEach((b) => {
  b.addEventListener('click', () => {
    clearInterval(timerInt);
    timerEnd = Date.now() + Number(b.dataset.min) * 60000;
    timerInt = setInterval(() => {
      const left = Math.max(0, Math.round((timerEnd - Date.now()) / 1000));
      timerLeft.textContent = fmt(left);
      clockMini.textContent = '⏱ ' + fmt(left);   // visible dans la pilule
      if (left === 0) {
        clearInterval(timerInt);
        clockMini.textContent = '✔ Fini !';
      }
    }, 500);
  });
});
document.getElementById('timer-stop').addEventListener('click', () => {
  clearInterval(timerInt);
  timerLeft.textContent = '--:--';
});

// ------------------------------------------------------------
// 8. NOTES EXPRESS (sauvegarde automatique locale)
// ------------------------------------------------------------
const notes = document.getElementById('notes');
notes.value = localStorage.getItem('vayli-notes') || '';
notes.addEventListener('input', () => localStorage.setItem('vayli-notes', notes.value));

// ------------------------------------------------------------
// 9. ETAGERE A FICHIERS (glisser-deposer, session en cours)
// ------------------------------------------------------------
const drop = document.getElementById('shelf-drop');
const shelfList = document.getElementById('shelf-list');
['dragover', 'dragenter'].forEach(ev =>
  drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach(ev =>
  drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', (e) => {
  e.preventDefault();
  for (const file of e.dataTransfer.files) {
    const li = document.createElement('li');
    li.textContent = '📄 ' + file.name;
    li.title = 'Clic pour ouvrir';
    const p = vayli.pathForFile(file);   // chemin disque reel du fichier
    li.addEventListener('click', () => vayli.openApp(p));
    shelfList.appendChild(li);
  }
});

// ------------------------------------------------------------
// 10. QUITTER
// ------------------------------------------------------------
document.getElementById('btn-quit').addEventListener('click', () => vayli.quit());
