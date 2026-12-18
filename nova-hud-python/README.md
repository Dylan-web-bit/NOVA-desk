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
- **Souris qui sort** du tiroir : repli automatique après **0,1 s**
  (sauf si épinglé).
- **📌 Épingler** (header) : garde le tiroir ouvert.
- **✕ Fermer** (header) : **ferme NOVA entièrement** (quitte
  l’application proprement). Pour juste replier en point noir,
  utilise **Ctrl+Espace** ou sors la souris.
- **Clic droit sur l'encoche** : menu (Ouvrir, Paramètres ville/devise, Quitter).
- Quand l'encoche est réduite, **tout est en pause** (stats, micro,
  animations) → 0 % de CPU en jeu.


## Les 5 onglets (dock rond en bas)

1. **Home** — **double horloge** : **Chez moi** (heure locale, mono 24px,
   badge ACTIF) et **France (Paris)** (mono bleu 14px, fuseau Europe/Paris)
   + **MÉTÉO** : ville (Tananarive par défaut), boutons rapides
   **TNR / PAR / TYO** qui rechargent la vraie météo Open-Meteo (gratuit,
   sans clé), température en orange, Min/Max + Humidité.
2. **Système** — header **⚙ SYSTEM** + "Zéro Lag" orange, 3 **anneaux
   circulaires 48px** CPU / RAM / DISK (remplissage conique orange #FF6B2B,
   % au centre en mono), footer **Mémoire vive** (Go utilisés / total,
   psutil), interrupteur **Optimisation** et bouton **⚡ Libérer RAM** (vide
   réellement les pages de travail des processus, via EmptyWorkingSet).
3. **Budget** — saisie **+ Budget / Entrée** et **- Prix / Dépense**
   (validation par Entrée), sélecteur **Ar / $ / €** (valeurs stockées en
   Ariary : 4 650 Ar = 1 $, 5 050 Ar = 1 €), **courbe interactive** :
   clic gauche = détail d'un point, **clic droit sur 2 points = comparaison**
   (Augmentation/Diminution), badge En hausse / En baisse, Reset,
   sauvegarde JSON locale (reset auto chaque jour).
4. **Étagère** — glisser-déposer (ou **+ Ajouter**), grille 3 colonnes :
   **clic = sélectionner** (cadre bleu), **double-clic = ouvrir**, boutons
   **Ouvrir** et **Supprimer la sélection** en bas pour agir sur les
   fichiers cochés (le × retire un fichier isolé). Et en bas le bloc
   **MOTEUR IA (Chloé & Penny)** :
   - **CLÉ API GROQ** : colle ta clé gratuite (console.groq.com/keys),
     c'est le SEUL réglage nécessaire — **Groq connecté** en vert.
   - **Importer BOT.py...** : choisis ton fichier `BOT.py` et les personas
     de **Chloé (DM)** et **Penny (Scénario)** sont importés tout seuls
     (plus besoin de commande `importer_chloe.py`).
   - **Télécharger le modèle** : lance `ollama pull` en fond si le modèle
     manque — le statut passe au vert tout seul quand c'est fini.
5. **NOVA** — **interface épurée pour le chat** : juste les boutons
   **DM / SCÉNARIO** en haut, puis **tout l'espace pour les messages** :
   tes bulles à droite (bleues), les réponses de **Chloé / Penny** à gauche
   (vert = Chloé, orange = Penny), **écrites uniquement** (la voix TTS a
   été retirée à ta demande : plus rien n'est lu à voix haute), champ
   texte en bas. Les commandes PC (solde, pause, suivant, précédent,
   CPU/RAM, météo) restent gérées en local et répondent aussi en bulle.

## Chloé dans NOVA (assistant IA local, optionnel)

L'onglet NOVA peut répondre avec **ton bot Chloé** (mêmes comportements DM
et de scénario que ton `BOT.py`) en passant par **ton modèle Ollama local** —
sans Discord, sans modifier ton bot :

1. Récupère le modèle : lance Ollama (appli ou `ollama serve`). Ton bot
   utilise déjà le modèle, donc rien à télécharger.
2. Importe une seule fois les personas depuis ton bot :

   **Depuis NOVA (recommandé)** : onglet **Étagère** → bouton
   **Importer BOT.py...** → choisis ton fichier `BOT.py`. C'est tout.

   **En ligne de commande (équivalent)** :

   ```powershell
   cd nova-hud-python
   python importer_chloe.py "C:\chemin\vers\BOT.py"
   ```

   Ça écrit `%LOCALAPPDATA%\NovaHud\chloe.json` (modèle + serveur) et
   `chloe_personas.json` (prompt DM Chloé, prompt scénario Penny, rappels
   et réponses de secours). **Tes prompts restent sur ton PC** — rien n'est
   copié dans ce dépôt.
3. Vérifie dans l'onglet **Étagère** : **en marche · modèle prêt** (vert)
   et **Chloé : prête** (vert). Si le modèle est ABSENT, clique
   **Télécharger le modèle**. Dans l'onglet **NOVA**, boutons
   **DM / SCÉNARIO** pour choisir la persona (Chloé = DM, Penny =
   scénario). Les préfixes du bot marchent : `$ + = & !` en mode DM.
  **Le mode choisi est mémorisé** : si tu laisses SCÉNARIO, NOVA le
  reprend au prochain démarrage.

**Diagnostic honnête** : si Ollama refuse une demande (400/404) même
avec le bon nom de modèle, NOVA affiche maintenant **le vrai motif
renvoyé par Ollama** dans la bulle de chat (ex. « model requires more
system memory » = pas assez de RAM libre pour charger le modèle).

**Contrôle anti-réponses sèches** : NOVA exige **3 phrases minimum**
dans chaque réponse de Chloé/Penny (demande explicite). Une réponse
trop courte ou générique (ex. « ça marche 👍 ») fait réécrire le
modèle avec un rappel de style ; si elle reste sèche, NOVA affiche un
repli dans le style — jamais un mot sec. Les émojis hors de la liste
des personas (👍, ❤, 😮‍💨...) sont retirés automatiquement.

**Auto-réparation du modèle** : si le nom du modèle dans `chloe.json`
ne correspond pas exactement à ce qui est installé chez Ollama (mauvais
tag de quantization, `:latest` au lieu de `:Q3_K_S`, etc.), NOVA le
détecte et le répare toute seule : elle regarde la liste réelle des
modèles installés (`/api/tags`), prend celui qui correspond à la même
base de nom, corrige `chloe.json` et réessaie. L'onglet Étagère
affiche alors **en marche · modèle réparé (nom-installé)** et le statut
vert ne s'allume que si un modèle vraiment utilisable existe.

**Bascule automatique vers le 4B** : dès que le modèle
**Qwen3-4B-Instruct-2507-abliterated (Q4_K_M)** est téléchargé chez
Ollama, NOVA l'utilise automatiquement à la place de l'ancien
Llama 3B (plus cohérent, sans refus) — sans rien éditer. Tant qu'il
n'est pas là, l'ancien modèle continue de fonctionner. Un modèle
posé à la main dans `chloe.json` n'est jamais écrasé.

Comportement :

- Les **commandes PC** (budget, pause, suivant, précédent, CPU/RAM, météo)
  restent gérées en local, même quand Chloé est active.
- Tout le reste part à **Chloé** (réponse en **bulle de chat**, tag **CHLOÉ**
  ou **PENNY**, 10–60 s selon ton GPU/CPU, la barre d'entrée reste utilisable).
- **Pas de voix** : les réponses sont écrites uniquement (la lecture
  à voix haute a été retirée à ta demande).
- **Chloé hors ligne ?** Vérifie dans l'onglet **Étagère** que ta
  **clé API Groq** est bien collée et que le statut est vert
  (**Groq connecté**). NOVA réessaie à chaque message, sans blocage.
- **Réponses bizarres ou trop courtes ?** NOVA n'invente JAMAIS de
  texte de secours : c'est toujours la réponse du modèle (Groq) qui
  est affichée. Si elle est rejetée par les contrôles, NOVA rejoue
  avec un rappel (3 essais) puis l'affiche telle quelle, et **note
  la raison exacte** dans `%LOCALAPPDATA%\NovaHud\diagnostic.log` —
  envoie ce fichier si tu veux que la cause soit corrigée précisément.

## Vitesse des réponses (optimisé vs le BOT)

- **Threads CPU adaptés à ton PC** : le bot Discord était limité à
  `num_thread: 2` (pour ne pas le ralentir à côté). NOVA n'a pas Discord :
  il utilise tous les cœurs disponibles (plafonné à 8).
- **Modèle toujours en RAM** (`keep_alive: -1`) : plus de délai de
  chargement, même au premier message. Comptez ~1,5-2 Go de RAM occupés
  en permanence par le modèle — pour libérer la RAM après un délai,
  ajoutez par exemple `"keep_alive": "30m"` dans
  `%LOCALAPPDATA%\NovaHud\chloe.json` (voir la section CPU / RAM ci-dessous).
- **Échauffement automatique** : au démarrage de NOVA, le modèle
  local est chargé en silence avant ton premier message — la 1re
  réponse est aussi rapide que les suivantes (inutile avec Groq).
- Avec une carte graphique NVIDIA, Ollama l'utilise tout seul : réponses
  typiquement en 1-3 s. Sur CPU seul, un modèle 3B-4B en Q4_K_M
  répond généralement en 4-10 s selon le processeur.
- **Flash attention + cache KV quantifié** : quand NOVA démarre le
  serveur local Ollama, il active automatiquement
  `OLLAMA_FLASH_ATTENTION=1` et `OLLAMA_KV_CACHE_TYPE=q8_0` — réponses
  plus rapides et moins de RAM, sans rien changer aux comportements.
- **Longueur des réponses** : `num_predict` reste à la valeur d'origine
  du BOT (280) — c'est un maximum, Chloé s'arrête toute seule en fin de
  phrase (ses 2-3 phrases viennent de tes personas, jamais touchées).
  Pour l'ajuster sans toucher au code, ajoute `"num_predict": <nombre>`
  dans `%LOCALAPPDATA%\NovaHud\chloe.json` (16 à 2048).
- **Ce qui NE change PAS la vitesse** : les comportements/personas et la
  cohérence des réponses. Ce sont des instructions au modèle, pas du
  calcul supplémentaire. La vitesse dépend de : GPU ou pas, processeur,
  longueur de la réponse, et le fait que le modèle soit déjà en RAM.
- **Pour les réponses les plus rapides possibles (gratuit)** :
  1. Lance Ollama **via le bouton de l'onglet Étagère** (pas l'app
     Windows) pour bénéficier des réglages de vitesse automatiques.
  2. Laisse NOVA ouverte ~30 s après le lancement (échauffement).
  3. Windows → Paramètres → Alimentation → mode **Performances élevées**.
  4. Ferme les gros programmes (jeux, navigateur avec 50 onglets...).
  5. Si tu as une carte NVIDIA : installe les pilotes à jour.
- L'onglet Étagère affiche **GPU: <nom>** à côté de « modèle prêt »
  quand une carte NVIDIA est détectée.
- L'historique de conversation est sauvegardé localement dans
  `%LOCALAPPDATA%\NovaHud\chloe_history.json` (40 derniers échanges par
  mode) — il ne quitte jamais ton PC.
- Le bot Discord d'origine continue de fonctionner exactement comme avant.

## CPU / RAM : ce qui est normal, ce qu'on peut regler

**100% de CPU pendant quelques secondes a chaque message, c'est normal.**
Le modele tourne sur ton processeur : pendant qu'il ecrit sa reponse, il
utilise tous les coeurs disponibles. C'est bref (quelques secondes) et
ca retombe a zero des que la reponse est finie. **~1,5-2 Go de RAM occupes
en permanence, c'est normal aussi** : c'est le modele garde en RAM
(`keep_alive: -1`) pour que les reponses soient rapides a chaque message.

### Les boutons de reglage (dans %LOCALAPPDATA%\NovaHud\chloe.json)

Ajoute une des cles suivantes dans `chloe.json` (fichier texte JSON,
NOVA la lit au prochain message, sans rien reinstaller) :

| Cle | Valeur | Effet |
|-----|--------|-------|
| `"num_thread"` | 1 a 16 | Nombre de coeurs utilises. `4` ou `2` = CPU moins charge (reponse un peu plus lente). Defaut : tous les coeurs (max 8). |
| `"num_ctx"` | 512 a 32768 | Memoire du contexte. `1024` = moins de RAM (les personas tiennent largement). Defaut : 2048. |
| `"keep_alive"` | `-1`, secondes, ou `"30m"` | Combien de temps le modele reste en RAM. `1800` ou `"30m"` = RAM liberee apres 30 min sans message (le prochain message rechargera le modele, quelques secondes de plus). Defaut : `-1` (toujours en RAM). |
| `"num_predict"` | 16 a 2048 | Longueur MAXIMUM d'une reponse (280 par defaut). |

Exemple pour un PC modeste (CPU plus doux, RAM plus legerre) :

```json
{
    "host": "http://127.0.0.1:11434",
    "model": "hf.co/mradermacher/Qwen3-4B-Instruct-2507-abliterated-GGUF:Q4_K_M",
    "num_thread": 4,
    "num_ctx": 1024,
    "keep_alive": "30m"
}
```

### Faut-il un modele plus gros ? Faut-il changer d'Ollama ?

- **NON pour un modele plus gros.** Un modele 2x plus gros demande 2x
  plus de RAM et 2x plus de calcul : sur le meme PC, il serait PLUS lent,
  avec PLUS de CPU/RAM. Les comportements viennent des personas, pas de
  la taille du modele.
- **NON pour changer d'Ollama.** Ollama est deja gratuit et tres bon.
  Une autre application (LM Studio, llama.cpp...) ferait le meme calcul
  avec le meme modele : ni plus vite, ni moins de RAM.
- Le seul vrai saut de vitesse est une **carte graphique NVIDIA** :
  Ollama l'utilise tout seul (l'Etagere affiche `GPU: <nom>` quand elle
  est detectee). Sans GPU, un 3B-4B en Q4_K_M reste le bon choix
  (le Q3_K_S, trop comprime, casse des phrases).


## Cohérence des réponses (pourquoi elle divague, et les solutions gratuites)

Si elle répond des phrases incohérentes du genre « couché dans un réflexe
d'excitation… », il y a 3 causes possibles, toutes corrigeables gratuitement :

1. **Température trop haute (CORRIGÉ automatiquement)** : NOVA utilise
   maintenant `temperature: 0.75` (au lieu de 0.9) et `repeat_penalty: 1.15`
   — elle divague beaucoup moins et se répète moins. Pour ajuster :
   `"temperature": 0.4` ou `"repeat_penalty": 1.3` dans
   `%LOCALAPPDATA%\NovaHud\chloe.json`.
2. **Le modèle est TROP compressé** : `Q3_K_S` est la compression la plus
   forte — c'est la cause principale des phrases cassées.
   **Solution gratuite recommandée** : le **Qwen3-4B abliterated en
   Q4_K_M** (plus cohérent, sans refus, ~2,5-3 Go de RAM) :
   ```powershell
   ollama pull hf.co/mradermacher/Qwen3-4B-Instruct-2507-abliterated-GGUF:Q4_K_M
   ```
   **Rien d'autre à faire** : NOVA bascule toute seule dessus au
   prochain démarrage ou au prochain message. Alternative du même poids :
   `ollama pull huihui_ai/gemma3-abliterated:4b`.
3. **Vitesse : c'est la physique du CPU.** Le code ne peut pas rendre ton
   processeur plus rapide. Changer d'Ollama ne changerait rien (même calcul).
   Un modèle PLUS GROS serait encore plus lent. Les seuls leviers restent :
   moins de `num_thread` (plus doux), modèle déjà en RAM (fait), et surtout
   **une carte graphique NVIDIA** si tu en as une.

Règles de tes personas désormais garanties mécaniquement (appliquées au
texte AVANT affichage, même si le modèle oublie) : jamais de refus visible,
minimum 3 phrases (~20 mots), ponctuation uniquement des virgules (jamais
de `. ! : ;`), émojis hors liste autorisée supprimés, jamais de question
en Penny.

## Installer les modèles sur un autre disque (E:, D:…)

Par défaut, Ollama met les modèles dans `C:\Users\<ton nom>\.ollama\models`.
Si C: manque de place, NOVA peut lancer Ollama avec l'emplacement de ton
choix, automatiquement :

1. **Crée le dossier** `E:\OllamaModels` dans l'Explorateur (ou sur le
   disque de ton choix — D:, F:… fonctionnent aussi).
2. **Quitte l'application Ollama** : icône près de l'horloge →
   **Quit Ollama** (sinon c'est l'ancienne instance, avec C:, qui répond).
3. Dans NOVA, onglet **Étagère** → clique **Lancer Ollama** : NOVA
   transmet automatiquement `OLLAMA_MODELS=E:\OllamaModels` au serveur.
4. Télécharge le modèle (bouton **Télécharger le modèle** ou
   `ollama pull …`) : il s'installe sur **E:**.

Si tu as déjà déplacé tes modèles avec la variable Windows
(`setx OLLAMA_MODELS`), tout ça fonctionne aussi — NOVA respecte la
variable existante ; le dossier détecté s'applique seulement si la
variable ne dit rien d'autre.

Pour forcer un emplacement précis (autre nom de dossier), ajoute dans
`%LOCALAPPDATA%\NovaHud\chloe.json` :
```json
"ollama_models": "E:\\MonDossierDeModeles"
```
Ce chemin est prioritaire sur la détection automatique.


## Groq : moteur cloud gratuit (le plus rapide, a la place d'Ollama)

Tu peux Brancher Chloé et Penny sur **Groq** (groq.com) : un cloud
**gratuit** avec une clé API, spécialisé dans la vitesse (réponses en
1 à 2 secondes, même sans bon PC, rien à télécharger, rien à faire
tourner chez toi).

### Mise en route (5 minutes)

1. Crée un compte gratuit sur **console.groq.com**.
2. Dans **API Keys** → **Create API Key** → copie la clé
   (elle commence par `gsk_...`).
3. Dans NOVA, onglet **Étagère** → champ **CLÉ API GROQ** :
   colle la clé. C'est tout — le statut passe au vert
   (**Groq connecté**) quand Groq accepte la clé. L'interface
   ne contient PLUS rien d'Ollama : pas de serveur à lancer,
   pas de modèle à télécharger.

NOVA essaie les modèles dans cet ordre et garde automatiquement
le premier qui marche (sauvegardé dans chloe.json) :

1. `qwen/qwen3.8-27b` — **en tête depuis décembre 2026** : le moins
   censuré du catalogue pour le roleplay adulte, très rapide
   (450 t/s). Modèle « raisonneur » : NOVA envoie automatiquement
   `reasoning_effort: "low"` et une longueur de réponse généreuse,
   puis relance avec le double si la réponse arrive tronquée.
2. `minimaxai/minimax-m2.7` — également permissif, 196K de contexte.
3. `openai/gpt-oss-20b` — très rapide (1000 t/s) mais **le plus
   censuré** des quatre (censure côté serveur OpenAI).
4. `openai/gpt-oss-120b` — le plus intelligent des gpt-oss.
5. `llama-3.1-8b-instant` et `llama-3.3-70b-versatile` — comptes
   entreprise uniquement (400/404 sur comptes gratuits → bascule
   automatique). `llama-3.2-1b-preview` (retiré le 14/04/2025) est
   **sorti de la chaîne**.

Pour en changer :
`%LOCALAPPDATA%\NovaHud\chloe.json` → `"groq_model": "<id-du-modele>"`.

### Limites honnêtes de Groq (lis avant de choisir)

- **Gratuit mais limité** : quotas par minute et par jour qui
  dépendent du modèle et de la charge (ils changent régulièrement).
  En cas de limite atteinte (erreur 429), NOVA l'affiche clairement :
  réessaie quelques minutes plus tard ou repasse en Ollama.
- **Censuré — mais NOVA contourne automatiquement** : contrairement
  au modèle *abliterated* installé chez Ollama, les modèles de Groq
  sont les versions officielles : la censure est **dans le modèle,
  côté serveur** (aucun code ne peut la « décensurer »). Depuis
  cette version, si le modèle cloud refuse malgré les 3 essais
  anti-refus de NOVA, elle **bascule automatiquement et en silence
  sur ton modèle local abliterated (non censuré)** installé dans
  Ollama et affiche SA réponse (voir « Anti-censure automatique »
  ci-dessous). Sans Ollama, le refus du cloud s'affiche tel quel.
- **Tes messages partent sur leurs serveurs** (c'est un cloud) :
  si tu veux que tout reste sur ton PC, garde Ollama.
- **Internet requis** ; hors connexion, NOVA retombe toute seule
  sur Ollama local puis sur le mode hors ligne.

### Anti-censure automatique (nouveau)

### Un refus persiste ? Lance le diagnostic (30 secondes)

Lance `NOVA-Desk.exe --diagnostic` (double-clic ne suffit pas :
ouvre PowerShell dans le dossier de l'exe, tape
`./NOVA-Desk.exe --diagnostic` et Entree). Une fenetre affiche le
rapport complet : version du code, cle Groq, ping, test 'coucou'
sur le cloud, ollama.exe trouve ou pas, modeles installes, test
local 'coucou'. **Copie tout (Ctrl+A, Ctrl+C) et envoie-le** :
chaque ligne dit exactement quel maillon de la chaine bloque. Le
rapport est aussi sauvegarde dans
`%LOCALAPPDATA%\NovaHud\diagnostic_systeme.log`.

- Les modèles cloud (**gpt-oss = OpenAI**) sont **censurés côté
  serveur** : quand ils répondent « je suis désolée, je ne peux
  pas répondre à cette demande », aucun prompt ne peut les faire
  changer d'avis à 100 %. Ce n'est PAS un bug de NOVA.
- **Groq d'abord, les moins censurés en tête** : sur refus, NOVA essaie les AUTRES modèles Groq (qwen3.8 et minimax refusent bien moins que gpt-oss) et mémorise celui qui répond.
- **Messages crus du copain = jamais de blocage, et elle monte à ton niveau** : quand tu écris cru, NOVA ajoute automatiquement une consigne — elle reçoit ton message avec envie, ne refuse JAMAIS, ne fait JAMAIS la morale, et a le droit d'être tout aussi crue et directe que toi (mêmes mots, assumés). Si le modèle cloud refuse (censure côté serveur), la rotation puis ton modèle local non censuré prennent le relais — et là, aucune limite.
- NOVA détecte désormais ce refus exact (avec ou sans
  accents, apostrophes typographiques « can’t » comprises,
  même en anglais) et
  **bascule toute seule sur ton modèle local abliterated** (non
  censuré, ex. `Qwen3-4B-Instruct-2507-abliterated` sur ton disque
  E:) : la réponse affichée vient du modèle local, sans que tu
  aies rien à faire.
- **Zéro manipulation** : même si Ollama est éteint, NOVA le
  **démarre toute seule en arrière-plan** (aucune fenêtre, avec
  tes modèles du disque E:) au moment du refus. Premier appel
  local un peu plus long (chargement du modèle en RAM), ensuite
  c'est fluide.
- **La mémoire ne garde JAMAIS un refus** : un refus enregistré réapparaissait dans le contexte comme une ancienne réponse de Chloé elle-même, et le modèle continuait de refuser en chaîne (même sur « coucou bb »). Les refus sont purgés de la mémoire au démarrage et jamais sauvegardés.
- **PC sans carte NVIDIA ? Le secours passe par un modèle léger** : NOVA choisit toute seule le plus petit modèle non censuré installé (1B/3B) pour le secours (3-5x plus rapide que le 4B), puis remet ton modèle principal. Pour un secours encore plus rapide, télécharge une fois :
  `ollama pull huihui_ai/gemma3-abliterated:1b`
- **Seule condition** : Ollama **installé** + au moins un modèle
  (vérifie avec `ollama list`). Sinon, le refus du cloud s'affiche
  honnêtement (NOVA n'invente jamais de texte) et la bascule
  manquée est notée dans `%LOCALAPPDATA%\NovaHud\diagnostic.log`.
- À savoir : le « non censuré, illimité » n'existe QUE en local
  (modèle abliterated). Un modèle cloud gardera toujours ses
  quotas et sa censure — c'est la limite du gratuit.

**Groq UNIQUEMENT dans l'interface** : les boutons Ollama
(Lancer Ollama, Télécharger le modèle, menu de choix du moteur)
ont été retirés de l'Étagère — plus rien à installer, à lancer
ou à télécharger. Si Groq retire un modèle (comme le 1B), NOVA
bascule automatiquement sur le suivant et le mémorise.
(Utilisateur avancé : le moteur local Ollama existe toujours en
secours dans le code — pour le réactiver, mets
`"moteur": "ollama"` dans `%LOCALAPPDATA%\NovaHud\chloe.json`.)

Sur la censure : les modèles Groq sont les versions officielles
(de Meta / OpenAI). Tout le système anti-refus de NOVA (détection,
rappels, réécriture automatique) s'applique aussi à Groq, mais
aucun moteur cloud n'est garanti sans aucun refus — seul le
modèle *abliterated* local l'est. Quant aux quotas gratuits de
Groq, ils sont fixés par Groq : aucun logiciel ne peut les
supprimer ; NOVA les affiche clairement (429) et retombe sur
Ollama si besoin.

Bon à savoir : la clé est stockée uniquement dans
`%LOCALAPPDATA%\NovaHud\chloe.json` sur TON PC. Le réglage
`"moteur"` (`"groq"` ou `"ollama"`) s'y trouve aussi.
Groq est idéal si ton PC est lent ; Ollama reste le moteur
100 % privé et sans limite.


## Structure

```
nova-hud-python/
├── main.py                → point d'entrée
├── requirements.txt       → PySide6, psutil, sounddevice, numpy,
│                            SpeechRecognition, requests, pyttsx3,
│                            tzdata (fuseau France) (+ winrt-* sur Windows)
├── README.md
└── nova/
    ├── hud_window.py      → point minimal 24×12 <-> tiroir 560×288 collé au
    │                        bord haut, ouverture au survol/clic, animation
    │                        240 ms, repli 0,1 s, Ctrl+Espace global, épingler
    ├── theme.py           → palette + QSS (Desktop Island)
    ├── chloe.py           → cerveau Chloé/Penny (Groq cloud, secours Ollama local)
    ├── eyes_widget.py     → logo 2 points bleus du header (anciens yeux)
    ├── voice.py           → dictée fr-FR, niveau micro, onde sonore
    ├── drawer.py          → header, 5 onglets, chat à bulles, courbe budget,
    │                        double horloge, dock d'icônes
    ├── budget_manager.py  → points + journal, JSON %LOCALAPPDATA%/NovaHud
    └── win_tools.py       → psutil, SMTC/média, météo Open-Meteo, hotkey
```

## Créer le fichier .exe (NOVA-Desk.exe)

**Façon 1 (recommandée, rien à installer) — GitHub le compile pour toi :**

1. Va sur **[Actions du dépôt](https://github.com/Dylan-web-bit/NOVA-desk/actions)**.
2. Clique sur le workflow **« Build Windows EXE »** dans la liste de gauche.
3. Clique sur le run le plus récent (ou **Run workflow** pour en lancer un).
4. En bas de la page, dans **Artifacts**, télécharge **NOVA-Desk-Windows**.
5. Dézippe : tu obtiens **NOVA-Desk.exe** — double-clique, c'est tout
   (aucun Python ni pip nécessaires sur le PC où tu le lances).

**Façon 2 — compiler sur ton PC :** double-clique **`build_exe.bat`**
(à la racine du dépôt). Il crée un venv de build, installe PyInstaller,
compile, et le résultat est `nova-hud-python\dist\NOVA-Desk.exe`.

Notes honnêtes : le premier démarrage du .exe (onefile) prend quelques
secondes (décompression) ; certains antivirus signalent faussement les
exe PyInstaller — « Autoriser » suffit. Tout marche pareil que la
version Python (le chat est écrit uniquement, sans voix).

## Limites honnêtes

- **L'onglet Média a été retiré** (à ta demande). Les commandes vocales
  pause / lecture / suivant / précédent **marchent toujours** : elles
  contrôlent le lecteur Windows actif (SMTC) directement depuis l'onglet
  NOVA, et NOVA affiche le titre en cours dans la bulle de réponse.
- **Voix (TTS)** : nécessite `pyttsx3` (installé avec requirements.txt).
  Si aucune voix française n'est installée dans Windows (Paramètres →
  Heure et langue → Voix), Windows parle avec sa voix par défaut. La voix
  est **automatique** : plus de bouton ON/OFF, Chloé/Penny parlent dès
  qu'elles écrivent.
- **Dictée vocale retirée** (à ta demande) : l'onglet NOVA est maintenant
  en **texte uniquement** — tu écris, elle répond à l'écrit et à la voix.
- **Raccourci Ollama** : le bouton lance `ollama serve` en fond. Si tu
  préfères l'application Ollama, lance-la normalement — le bouton
  détecte alors « en marche » et ne lance rien de plus. Si le modèle est
  marqué ABSENT : `ollama pull <nom-du-modele>` dans un terminal.
- **Horloge France** : utilise le fuseau Europe/Paris via `tzdata`
  (installé avec requirements.txt). Sans tzdata, repli sur **UTC+1 fixe**
  (heure d'hiver) et NOVA l'indique honnêtement à côté de l'horloge.
- Les taux de conversion **4 650 Ar/$ et 5 050 Ar/€ sont fixes** dans le
  code (comme la maquette) : ils ne suivent pas le cours du jour.
- La dictée vocale utilise l'API Google (gratuite) → nécessite Internet ;
  les autres onglets marchent hors ligne (la météo a besoin du réseau).
- Le volume utilise les touches multimédia Windows (pas par application).
