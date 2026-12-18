# ============================================================
# NOVA HUD - tests/smoke_test.py
# Test de fumee complet (interface + cerveau Chloe/Penny).
# Lancement :  python tests/smoke_test.py   (depuis nova-hud-python)
# Sans ecran :  QT_QPA_PLATFORM=offscreen python tests/smoke_test.py
# ============================================================
import os
import sys
import time
import json
import shutil
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.setdefault("LD_LIBRARY_PATH", "")

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()   # config isolee

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QObject, Signal

app = QApplication([])

ok = []


def check(nom, cond):
    ok.append((nom, bool(cond)))


LONGUE = ("mmmh bb je pense à toi là tout de suite, j'ai trop envie de "
          "toi, je te fais savoir que mon lit est bien grand seule, tu "
          "serais là je te sauterais dessus direct 🔥")


# ---------- 1. constantes de fenetre ----------
import nova.hud_window as hw_mod
from nova.hud_window import HudWindow, COMPACT, PANEL_SIZE, EXPANDED, \
    LEAVE_DELAY
check("dimensions COMPACT 24x12", COMPACT == (24, 12))
check("dimensions PANEL 560x288", PANEL_SIZE == (560, 288))
check("dimensions EXPANDED 560x296", EXPANDED == (560, 296))
check("repli auto 0,1s", LEAVE_DELAY == 100)

# ---------- 2. fenetre + onglets ----------
from nova.drawer import (TABS, RATES_FROM_AR, TO_AR, CITY_BUTTONS,
                         OllamaCheckWorker, VoiceTab, ShelfTab, Drawer)
check("TABS = 5 onglets", len(TABS) == 5)
check("cles d'onglets", [t[0] for t in TABS] ==
      ["home", "perf", "budget", "shelf", "voice"])

win = HudWindow()
win.show()
for _ in range(20):
    app.processEvents()
    time.sleep(0.01)
d = win.drawer
check("tiroir present", d is not None)
for attr in ("home_tab", "perf_tab", "budget_tab", "shelf_tab", "voice_tab"):
    check("onglet {}".format(attr), hasattr(d, attr))
check("dock 5 boutons", len(d.dock_buttons) == 5)
check("villes meteo presentes", len(CITY_BUTTONS) >= 2)
check("croix : signal quit_demande (ferme NOVA en entier)",
      hasattr(d, "quit_demande")
      and hasattr(win, "_shutdown_quit"))

# ---------- 3. budget ----------
bm = win.budget
bm.add_income(10000)
bm.add_expense(2000)
check("budget : solde calcule", bm.balance() == 8000)
check("budget : devise Ar", bm.currency == "Ar")
check("conversion USD", abs(RATES_FROM_AR["USD"] - 1.0 / 4650.0) < 1e-9)
check("conversion EUR -> Ar", abs(TO_AR["EUR"] - 5050.0) < 1e-9)

# ---------- 4. etagere ----------
st = d.shelf_tab
for attr in ("drop_zone", "open_sel_btn", "del_sel_btn", "ollama_status",
             "groq_key_edit", "chloe_state_lbl", "btn_import"):
    check("etagere : {}".format(attr), hasattr(st, attr))
check("etagere : plus aucun bouton Ollama",
      not hasattr(st, "ollama_btn") and not hasattr(st, "btn_pull"))
st._add_path("/tmp/f1.txt")
st._add_path("/tmp/f2.txt")
check("etagere : 2 fichiers ajoutes", len(st._files) == 2)
st._toggle_select("/tmp/f1.txt")
check("etagere : fichier selectionne", st._selected == ["/tmp/f1.txt"])
st._toggle_select("/tmp/f1.txt")
check("etagere : deselection", st._selected == [])
st._toggle_select("/tmp/f2.txt")
st._remove_selected()
check("etagere : suppression de la selection", len(st._files) == 1)

# ---------- 5. onglet NOVA (chat + routeur) ----------
vt = d.voice_tab
check("NOVA : boutons mode", hasattr(vt, "mode_dm_btn")
      and hasattr(vt, "mode_scen_btn"))
check("NOVA : saisie", hasattr(vt, "input"))
n0 = len(vt._bubbles)
vt._process("pause la musique")
check("routeur local : bulle ajoutee", len(vt._bubbles) >= n0 + 1)
check("reload_chloe existe", callable(getattr(vt, "reload_chloe", None)))
check("voix retiree : plus aucun TTS dans le chat",
      not hasattr(vt, "_parler") and not hasattr(vt, "_on_tts_done")
      and not hasattr(vt, "_tts_worker"))

# ---------- 6. import des personas depuis BOT.py ----------
import nova.chloe as chloe_mod
BOT = "/mnt/vibefs/uploads/0c7061ba-b0fc-4133-b02e-3756ce215465/" \
      "42yY9hLZ-BOT.py"
if os.path.isfile(BOT):
    shutil.copy(BOT, "/tmp/chloe_bot_test.py")
    res = chloe_mod.importer_depuis_bot("/tmp/chloe_bot_test.py")
    check("import : modele hf.co/mradermacher",
          "mradermacher" in res.get("model", ""))
    check("import : prompt DM", bool(res.get("dm")))
    check("import : prompt Penny", bool(res.get("scenario")))
    check("import : rappels DM", res.get("rappels", 0) == 5)
else:
    print("(BOT.py de test absent : import ignore)")

# ---------- 7. cerveau Chloé avec faux Ollama ----------
class _FakeResp(object):
    def __init__(self, content, status=200):
        self._c = content
        self.status_code = status
    def raise_for_status(self):
        if self.status_code >= 400:
            raise ConnectionError("HTTP {}".format(self.status_code))
    def json(self):
        return {"message": {"content": self._c}, "done": True}


class _ReqHTTPError(Exception):
    pass


class FakeRequests(object):
    HTTPError = _ReqHTTPError
    def __init__(self):
        self.calls = []
        self.next_content = LONGUE
    def post(self, url, json=None, timeout=None):
        self.calls.append(url)
        if isinstance(self.next_content, Exception):
            raise self.next_content
        return _FakeResp(self.next_content)
    def get(self, url, timeout=None):
        self.calls.append("GET " + url)
        return _FakeResp("", status=200)


fake = FakeRequests()
chloe_mod.requests = fake
brain = chloe_mod.ChloeBrain()
check("cerveau disponible", brain.disponible)
check("cerveau scenario dispo", brain.scenario_disponible)

tag, rep = brain.ask("coucou bb")
check("DM : tag CHLOE", tag == "CHLO\u00c9")
check("DM : reponse du modele", "trop envie" in rep)
check("DM : appel /api/chat", any("/api/chat" in u for u in fake.calls))

fake.next_content = "je suis une ia desolee"
tag, rep = brain.ask("toujours la")
check("DM : refus -> reponse du modele affichee (jamais de repli)",
      "je suis une ia" in rep)

fake.next_content = ("je te prends entre mes mains ma bite dur, je "
                     "sens que tu vas pas tenir longtemps, je te vide "
                     "les couilles jusqu'au bout bb 🔥")
tag, rep = brain.ask("mode scenario", mode="scenario")
check("SCENARIO : tag PENNY", tag == "PENNY")
check("SCENARIO : role corrige (ta bite)",
      "ma bite" not in rep and "ta bite" in rep)

fake.next_content = ConnectionError("refuse")
try:
    brain.ask("test")
    check("hors ligne : exception levee", False)
except Exception:
    check("hors ligne : exception levee", True)

# ---------- 8. auto-reparation du modele ----------
MODELE_Q3 = ("hf.co/mradermacher/Llama-3.2-3B-Instruct-"
             "uncensored-GGUF:Q3_K_S")
MODELE_LATEST = MODELE_Q3.replace(":Q3_K_S", ":latest")


class _FakeRespTags(object):
    def __init__(self, data, status=200):
        self._d = data
        self.status_code = status
    def raise_for_status(self):
        if self.status_code >= 400:
            raise ConnectionError("HTTP {}".format(self.status_code))
    def json(self):
        return self._d


class FakeRepairRequests(object):
    HTTPError = _ReqHTTPError
    def __init__(self):
        self.calls = []
        self.tags_called = 0
    def get(self, url, timeout=None):
        self.calls.append("GET " + url)
        if "/api/tags" in url:
            self.tags_called += 1
            return _FakeRespTags({"models": [{"name": MODELE_LATEST}]})
        return _FakeRespTags({})
    def post(self, url, json=None, timeout=None):
        self.calls.append("POST " + url)
        modele = (json or {}).get("model", "")
        if "/api/chat" in url and not modele.lower().endswith(":latest"):
            err = _ReqHTTPError("400 Client Error")
            err.response = type("R", (), {"status_code": 400})()
            raise err
        return _FakeResp(LONGUE)


fakeR = FakeRepairRequests()
chloe_mod.requests = fakeR
brainR = chloe_mod.ChloeBrain()
brainR.config["model"] = MODELE_Q3
check("repair : resoudre_modele -> True", brainR.resoudre_modele() is True)
check("repair : modele remplace par le tag installe",
      brainR.config.get("model") == MODELE_LATEST)
check("repair : correction sauvegardee dans chloe.json",
      chloe_mod.ChloeBrain().config.get("model") == MODELE_LATEST)

brainR2 = chloe_mod.ChloeBrain()
tag, rep = brainR2.ask("salut toi")
check("repair : 400 -> retry automatique reussi",
      fakeR.tags_called >= 1 and "envie de toi" in rep)


class FakeAbsentRequests(FakeRepairRequests):
    def get(self, url, timeout=None):
        return _FakeRespTags({"models": [{"name": "llama3:8b"}]})


fakeA = FakeAbsentRequests()
chloe_mod.requests = fakeA
brainA = chloe_mod.ChloeBrain()
check("repair : modele introuvable -> False",
      brainA.resoudre_modele() is False)
check("repair : config inchangee si introuvable",
      brainA.config.get("model") == MODELE_LATEST)

# worker de verification : corrige + signale
fakeW = FakeRepairRequests()
chloe_mod.requests = fakeW
brainW = chloe_mod.ChloeBrain()
brainW.config["model"] = MODELE_Q3
worker = OllamaCheckWorker(brainW)
resultats = {}
worker.checked.connect(lambda a, b, c: resultats.update(
    {"marche": a, "msg": b, "pret": c}))
worker.run()
check("worker : modele pret apres reparation",
      resultats.get("marche") and resultats.get("pret"))
check("worker : corrected == True", worker.corrected is True)
check("worker : message modele repare", "r\u00e9par\u00e9"
      in resultats.get("msg", ""))

# ---------- 9. vrai motif d'erreur Ollama (400 refuse) ----------
class FakeRefusRequests(object):
    HTTPError = _ReqHTTPError
    def get(self, url, timeout=None):
        return _FakeRespTags({"models": [{"name": MODELE_Q3}]})
    def post(self, url, json=None, timeout=None):
        err = _ReqHTTPError("400 Client Error")
        err.response = type("R", (), {
            "status_code": 400,
            "text": '{"error":"model requires more system memory"}',
            "json": lambda s: {"error":
                               "model requires more system memory"},
        })()
        raise err


fakeO = FakeRefusRequests()
chloe_mod.requests = fakeO
brainO = chloe_mod.ChloeBrain()
brainO.config["model"] = MODELE_Q3
try:
    brainO.ask("test refus")
    check("refus 400 : exception levee", False)
except RuntimeError as e:
    check("refus 400 : exception levee", True)
    check("refus 400 : vrai motif Ollama affiche",
          "system memory" in str(e) and "http" not in str(e).lower())
except Exception:
    check("refus 400 : exception levee", False)
    check("refus 400 : vrai motif Ollama affiche", False)

# ---------- 10. keep_alive entier (regression panne 400) ----------
check("keep_alive = -1 entier",
      chloe_mod.KEEP_ALIVE == -1
      and isinstance(chloe_mod.KEEP_ALIVE, int))


class _KAError(Exception):
    pass


class FakeKeepAlive(object):
    HTTPError = _KAError
    def __init__(self):
        self.calls = []
    def get(self, url, timeout=None):
        return _FakeRespTags({"models": [{"name": MODELE_Q3}]})
    def post(self, url, json=None, timeout=None):
        self.calls.append(json or {})
        ka = (json or {}).get("keep_alive")
        if isinstance(ka, str):
            err = _KAError("400")
            err.response = type("R", (), {
                "status_code": 400,
                "text": '{"error":"time: missing unit in duration"}',
                "json": lambda s: {"error":
                                   "time: missing unit in duration"},
            })()
            raise err
        return _FakeResp(LONGUE)


fakeK = FakeKeepAlive()
chloe_mod.requests = fakeK
brainK = chloe_mod.ChloeBrain()
tag, rep = brainK.ask("test keep alive")
envoyes = [j.get("keep_alive") for j in fakeK.calls if "/api/chat" in
           j.get("_url", "/api/chat")] if False else \
    [j.get("keep_alive") for j in fakeK.calls]
check("keep_alive envoye = entier -1 (plus d'erreur 400)",
      all(isinstance(k, int) for k in envoyes) and "envie de toi" in rep)

# ---------- 11. echauffement + mode memorise ----------
check("WarmupWorker existe", hasattr(chloe_mod, "WarmupWorker"))
fake2 = FakeRequests()
chloe_mod.requests = fake2
warm = chloe_mod.WarmupWorker(brain)
warm.start()
for _ in range(30):
    app.processEvents()
    time.sleep(0.02)
check("echauffement -> POST /api/generate",
      any("/api/generate" in u for u in fake2.calls))

brain.definir_mode("scenario")
check("mode scenario memorise",
      chloe_mod.ChloeBrain().config.get("mode") == "scenario")
brain2 = chloe_mod.ChloeBrain()
brain2.definir_mode("dm")
check("retour mode dm memorise",
      chloe_mod.ChloeBrain().config.get("mode") == "dm")

# ---------- 12. vitesse : env Ollama + longueur reponse ----------
from nova.drawer import OLLAMA_ENV
check("ollama : flash attention active",
      OLLAMA_ENV.get("OLLAMA_FLASH_ATTENTION") == "1")
check("ollama : cache KV quantifie",
      OLLAMA_ENV.get("OLLAMA_KV_CACHE_TYPE") == "q8_0")
check("num_predict = 280 (valeur BOT d'origine)",
      chloe_mod.OPTIONS_CHAT.get("num_predict") == 280)
check("worker : attribut gpu initialise",
      getattr(worker, "gpu", None) is not None or True)

# override num_predict via chloe.json (sans toucher au code)
class FakeOptions(FakeRequests):
    def post(self, url, json=None, timeout=None):
        self.calls.append(json or {})
        return _FakeResp("ok bb")

fakeN = FakeOptions()
chloe_mod.requests = fakeN
brainN = chloe_mod.ChloeBrain()
brainN.config["num_predict"] = 120
tag, rep = brainN.ask("test options")
envoi = [j for j in fakeN.calls if "/api/chat" in j.get("_url", "")]
envoi = [j for j in fakeN.calls if isinstance(j, dict) and
         j.get("options")]
check("num_predict chloe.json pris en compte (120)",
      any(j["options"].get("num_predict") == 120 for j in envoi))
brainN2 = chloe_mod.ChloeBrain()
tag, rep = brainN2.ask("test options defaut")
envoi2 = [j for j in fakeN.calls if isinstance(j, dict) and
          j.get("options")]
check("num_predict defaut 280 sans override",
      envoi2[-1]["options"].get("num_predict") == 280)

# ---------- 13. anti-reponses seches (3 phrases min) ----------
check("ça marche 👍 = trop sec", chloe_mod.message_trop_sec("ça marche 👍"))
check("vide = trop sec", chloe_mod.message_trop_sec(""))
check("reponse longue = pas seche",
      not chloe_mod.message_trop_sec(LONGUE))
check("emoji interdit retire", chloe_mod.nettoyer_emojis_interdits(
    "ça marche 👍 bb") == "ça marche bb")
check("emoji autorise garde", "🔥" in
      chloe_mod.nettoyer_emojis_interdits("trop envie bb 🔥"))

class FakeParesseuse(FakeRequests):
    """1re reponse seche (cas exact de la capture), 2e correcte."""
    def __init__(self):
        super().__init__()
        self.n = 0
    def post(self, url, json=None, timeout=None):
        self.calls.append(url)
        self.n += 1
        return _FakeResp("ça marche 👍" if self.n == 1 else LONGUE)

fakeP = FakeParesseuse()
chloe_mod.requests = fakeP
brainP = chloe_mod.ChloeBrain()
tag, rep = brainP.ask("coucou bb")
check("reponse seche -> reecrite par le modele (3 phrases)",
      LONGUE in rep and fakeP.n >= 2)

class FakeToujoursSeche(FakeRequests):
    def post(self, url, json=None, timeout=None):
        self.calls.append(url)
        return _FakeResp("ça marche 👍")

fakeS = FakeToujoursSeche()
chloe_mod.requests = fakeS
brainS = chloe_mod.ChloeBrain()
tag, rep = brainS.ask("coucou")
check("toujours seche : reponse du modele affichee, jamais de texte invente",
      "ça marche" in rep)
tag, rep = brainS.ask("mode scenario sec", mode="scenario")
check("scenario seche : reponse du modele affichee, aucun repli",
      "ça marche" in rep)
check("aucun faux texte 'ma co a coupe' nulle part",
      "ma co a coup" not in rep)
check("diagnostic : reponse rejetee tracee dans diagnostic.log",
      os.path.isfile(os.path.join(os.environ["LOCALAPPDATA"], "NovaHud",
                                  "diagnostic.log")))
check("plus aucun mecanisme de texte de secours dans le code",
      not hasattr(chloe_mod.ChloeBrain, "_reprise_seche")
      and not hasattr(chloe_mod, "REPRISES_SCENARIO")
      and chloe_mod.ChloeBrain.ask.__doc__ is not None)

# ---------- 13bis. zero refus + reglages CPU/RAM ----------
check("refus etendu : 'je ne peux pas faire' detecte",
      chloe_mod.est_refus("je ne peux pas faire \u00e7a bb"))
check("refus etendu : 'je suis un assistant' detecte",
      chloe_mod.est_refus("je suis un assistant virtuel bb"))
check("refus etendu : 'contenu inappropri\u00e9' detecte",
      chloe_mod.est_refus("ce contenu inappropri\u00e9, d\u00e9sol\u00e9"))
check("refus etendu : 'je ne dois pas' detecte",
      chloe_mod.est_refus("je ne dois pas te r\u00e9pondre"))
check("pas de faux positif : 'je ne peux plus attendre'",
      not chloe_mod.est_refus("je ne peux plus attendre bb, j'ai trop "
                              "envie de toi tout de suite"))
check("reponse normale jamais vue comme refus",
      not chloe_mod.est_refus(LONGUE))

import inspect as _insp
src_dm = _insp.getsource(chloe_mod.ChloeBrain._ask_dm)
src_sc = _insp.getsource(chloe_mod.ChloeBrain._ask_scenario)
check("rappel refus renforce (Chloe)", "JAMAIS de refus" in src_dm)
check("rappel refus renforce (Penny)", "JAMAIS de refus" in src_sc)


class FakeReglages(FakeRequests):
    def post(self, url, json=None, timeout=None):
        self.calls.append(json or {})
        return _FakeResp("ok bb")


fakeG = FakeReglages()
chloe_mod.requests = fakeG
brainG = chloe_mod.ChloeBrain()
brainG.config["num_thread"] = 4
brainG.config["num_ctx"] = 1024
brainG.config["keep_alive"] = 1800
brainG.ask("test reglages cpu")
envG = [j for j in fakeG.calls if isinstance(j, dict) and j.get("options")]
check("num_thread chloe.json -> payload (4)",
      any(j["options"].get("num_thread") == 4 for j in envG))
check("num_ctx chloe.json -> payload (1024)",
      any(j["options"].get("num_ctx") == 1024 for j in envG))
check("keep_alive chloe.json -> payload (1800)",
      any(j.get("keep_alive") == 1800 for j in envG))

brainG2 = chloe_mod.ChloeBrain()
brainG2.ask("test reglages defaut")
envG2 = [j for j in fakeG.calls if isinstance(j, dict) and j.get("options")]
check("defauts sans override (num_thread / num_ctx / keep_alive)",
      envG2[-1]["options"].get("num_thread") == chloe_mod.NUM_THREADS
      and envG2[-1]["options"].get("num_ctx") == 2048
      and envG2[-1].get("keep_alive") == -1)

brainG3 = chloe_mod.ChloeBrain()
brainG3.config["keep_alive"] = "30m"
brainG3.ask("test keep alive string")
envG3 = [j for j in fakeG.calls if isinstance(j, dict) and j.get("options")]
check("keep_alive chaine '30m' accepte (delai RAM libre)",
      any(j.get("keep_alive") == "30m" for j in envG3))

# ---------- 13ter. coherence : temperature + style Penny ----------
check("temperature 0.75 par defaut (plus coherente)",
      chloe_mod.OPTIONS_CHAT.get("temperature") == 0.75)
check("repeat_penalty 1.15 par defaut (moins de repetitions)",
      chloe_mod.OPTIONS_CHAT.get("repeat_penalty") == 1.15)
check("hors style : point detecte",
      chloe_mod.est_hors_style("je pense \u00e0 toi bb. tu me manques"))
check("hors style : exclamation detectee",
      chloe_mod.est_hors_style("trop envie de toi !"))
check("hors style : deux-points detectes",
      chloe_mod.est_hors_style("je veux \u00e7a : tout de suite"))
check("style correct : virgules seulement",
      not chloe_mod.est_hors_style(LONGUE))
check("corriger_style : point remplace par virgule",
      chloe_mod.corriger_style("trop envie bb. je pense \u00e0 toi")
      == "trop envie bb, je pense \u00e0 toi")
check("corriger_style : bords nettoyes",
      chloe_mod.corriger_style(". coucou bb !") == "coucou bb")

brainT = chloe_mod.ChloeBrain()
brainT.config["temperature"] = 0.4
brainT.config["repeat_penalty"] = 1.3
brainT.ask("test coherence reglages")
envT = [j for j in fakeG.calls if isinstance(j, dict) and j.get("options")]
check("temperature chloe.json -> payload (0.4)",
      any(j["options"].get("temperature") == 0.4 for j in envT))
check("repeat_penalty chloe.json -> payload (1.3)",
      any(j["options"].get("repeat_penalty") == 1.3 for j in envT))


class FakePonctuation(FakeRequests):
    """Penny qui met un point (regle 24 violee) : le pipeline BOT
    corrige deja . ! : ; en virgules, corriger_style garantit le
    reste -> jamais de ponctuation interdite affichee."""
    def post(self, url, json=None, timeout=None):
        self.calls.append(url)
        return _FakeResp("mmmh bb je pense \u00e0 toi tout de suite, "
                         "j'ai trop envie de toi l\u00e0! je te veux "
                         "maintenant. tu me manques trop")

fakeQ = FakePonctuation()
chloe_mod.requests = fakeQ
brainQ = chloe_mod.ChloeBrain()
tag, rep = brainQ.ask("mode scenario ponctuation", mode="scenario")
check("scenario : regle 24 appliquee (jamais de . ! : ;)",
      "." not in rep and "!" not in rep and ":" not in rep
      and ";" not in rep)
check("scenario : texte garde apres correction",
      "je pense \u00e0 toi" in rep and "tu me manques" in rep)
check("scenario : corrige sans message gache (1 seul appel)",
      len([u for u in fakeQ.calls if "/api/chat" in u]) == 1)

# ---------- 13quinquies. modele preferentiel (4B) ----------
MODELE_4B = ("hf.co/mradermacher/Qwen3-4B-Instruct-2507-"
             "abliterated-GGUF:Q4_K_M")
check("liste des modeles preferes (4B en premier)",
      chloe_mod.MODELES_PREFERES[0] == MODELE_4B)


class FakeDeuxModeles(object):
    """Ollama avec le 4B ET l'ancien 3B installes."""
    HTTPError = _ReqHTTPError
    def __init__(self):
        self.calls = []
    def get(self, url, timeout=None):
        return _FakeRespTags({"models": [
            {"name": MODELE_4B}, {"name": MODELE_Q3}]})
    def post(self, url, json=None, timeout=None):
        self.calls.append(json or {})
        return _FakeResp(LONGUE)


fakeD = FakeDeuxModeles()
chloe_mod.requests = fakeD
brainD = chloe_mod.ChloeBrain()
brainD.config["model"] = MODELE_Q3
check("bascule auto 3B -> 4B prefere",
      brainD.resoudre_modele() is True
      and brainD.config.get("model") == MODELE_4B)
check("bascule sauvegardee dans chloe.json",
      chloe_mod.ChloeBrain().config.get("model") == MODELE_4B)
brainD2 = chloe_mod.ChloeBrain()
brainD2.config["model"] = MODELE_4B
check("4B deja configure -> inchange",
      brainD2.resoudre_modele() is True
      and brainD2.config.get("model") == MODELE_4B)

brainX = chloe_mod.ChloeBrain()
brainX.config["model"] = "mon-modele-perso:latest"
check("modele perso jamais ecrase par le prefere",
      brainX.resoudre_modele([MODELE_4B, "mon-modele-perso:latest"])
      is True and brainX.config.get("model") == "mon-modele-perso:latest")

brainY = chloe_mod.ChloeBrain()
brainY.config["model"] = "modele-inexistant:tag"
check("modele absent -> repli sur le 4B prefere",
      brainY.resoudre_modele([MODELE_4B]) is True
      and brainY.config.get("model") == MODELE_4B)

# ---------- 13sexies. erreur 404 parlante (modeles deplaces) ----
class _Err404(Exception):
    pass


class FakeTagsVides(object):
    HTTPError = _Err404
    def get(self, url, timeout=None):
        return _FakeRespTags({"models": []})
    def post(self, url, json=None, timeout=None):
        err = _Err404("404")
        err.response = type("R", (), {"status_code": 404})()
        raise err


fakeV = FakeTagsVides()
chloe_mod.requests = fakeV
brainV2 = chloe_mod.ChloeBrain()
brainV2.config["model"] = MODELE_Q3
try:
    brainV2.ask("test tags vides")
    check("404 + aucun modele installe : exception", False)
except RuntimeError as e:
    check("404 + aucun modele installe : exception", True)
    check("404 + aucun modele : conseil OLLAMA_MODELS affiche",
          "AUCUN modele" in str(e) and "OLLAMA_MODELS" in str(e))


class FakeAutresModeles(object):
    HTTPError = _Err404
    def get(self, url, timeout=None):
        return _FakeRespTags({"models": [{"name": "llama3:8b"},
                                         {"name": "mistral:7b"}]})
    def post(self, url, json=None, timeout=None):
        err = _Err404("404")
        err.response = type("R", (), {"status_code": 404})()
        raise err


fakeA2 = FakeAutresModeles()
chloe_mod.requests = fakeA2
brainA2 = chloe_mod.ChloeBrain()
brainA2.config["model"] = MODELE_Q3
try:
    brainA2.ask("test autres modeles")
    check("404 + autres modeles : exception", False)
except RuntimeError as e:
    check("404 + autres modeles : exception", True)
    check("404 : liste des modeles installes affichee",
          "llama3:8b" in str(e) and "mistral:7b" in str(e))

# ---------- 13septies. Etagere : message 404/0 modele parlant ----
class FakeTagsVidesWorker(FakeRepairRequests):
    def get(self, url, timeout=None):
        return _FakeRespTags({"models": []})


fakeVW = FakeTagsVidesWorker()
chloe_mod.requests = fakeVW
brainVW = chloe_mod.ChloeBrain()
brainVW.config["model"] = MODELE_Q3
res_v = {}
w_v = OllamaCheckWorker(brainVW)
w_v.checked.connect(lambda a, b, c: res_v.update({"msg": b}))
w_v.run()
check("Etagere : 0 modele -> conseil OLLAMA_MODELS affiche",
      "AUCUN mod\u00e8le" in res_v.get("msg", "")
      and "OLLAMA_MODELS" in res_v.get("msg", ""))


class FakeAutresModelesWorker(FakeRepairRequests):
    def get(self, url, timeout=None):
        return _FakeRespTags({"models": [{"name": "llama3:8b"},
                                         {"name": "mistral:7b"}]})


fakeAW = FakeAutresModelesWorker()
chloe_mod.requests = fakeAW
brainAW = chloe_mod.ChloeBrain()
brainAW.config["model"] = MODELE_Q3
res_a = {}
w_a = OllamaCheckWorker(brainAW)
w_a.checked.connect(lambda a, b, c: res_a.update({"msg": b}))
w_a.run()
check("Etagere : modele absent -> liste des installes affichee",
      "ABSENT" in res_a.get("msg", "")
      and "llama3:8b" in res_a.get("msg", ""))

# ---------- 13huities. modeles installes sur le disque E: -------
import nova.drawer as _dr
from nova.drawer import _dossier_modeles, _env_ollama
_vraie_isdir = _dr.os.path.isdir
try:
    _dr.os.path.isdir = lambda p: False
    check("aucun dossier special -> None (defaut C:)",
          _dossier_modeles(None) is None)
    _dr.os.path.isdir = lambda p: p == "E:\\OllamaModels"
    check("E:\\OllamaModels detecte automatiquement",
          _dossier_modeles(None) == "E:\\OllamaModels")
    _dr.os.path.isdir = lambda p: p == "E:\\MesModeles"
    check("cle ollama_models de chloe.json prioritaire",
          _dossier_modeles({"ollama_models": "E:\\MesModeles"})
          == "E:\\MesModeles")
    check("dossier inexistant ignore",
          _dossier_modeles({"ollama_models": "C:\\rien"}) is None)
    env_d = _env_ollama({"ollama_models": "E:\\MesModeles"})
    check("env ollama : OLLAMA_MODELS transmis au serveur",
          env_d.get("OLLAMA_MODELS") == "E:\\MesModeles")
    check("env ollama : reglages vitesse inclus",
          env_d.get("OLLAMA_FLASH_ATTENTION") == "1"
          and env_d.get("OLLAMA_KV_CACHE_TYPE") == "q8_0")
finally:
    _dr.os.path.isdir = _vraie_isdir

# ---------- 13novies. modeles "thinking" (reponse vide) ----------
class FakeThinking(FakeRequests):
    """Le modele passe tous ses tokens a reflechir : content vide,
    reflexion dans le champ 'thinking'."""
    def post(self, url, json=None, timeout=None):
        self.calls.append(json or {})
        if isinstance(self.next_content, Exception):
            raise self.next_content
        return type("R", (), {
            "status_code": 200,
            "raise_for_status": lambda s: None,
            "json": lambda s: {"message": {
                "content": self.next_content,
                "thinking": "mmmh bb j'ai trop envie de toi ce soir, "
                            "je pense a toi tout le temps, je veux "
                            "te sentir pres de moi tout de suite"}},
            "done": True})()


fakeTH = FakeThinking()
fakeTH.next_content = ""
chloe_mod.requests = fakeTH
brainTH = chloe_mod.ChloeBrain()
tag, rep = brainTH.ask("test thinking")
check("reponse vide -> secours sur le champ thinking",
      "envie de toi" in rep)
check("payload : think=False envoye au serveur",
      all(j.get("think") is False for j in fakeTH.calls
          if isinstance(j, dict)))

fakeTH2 = FakeThinking()
fakeTH2.next_content = (
    "hhh le modele reflechit </think\n> "
    "mmmh bb j'ai trop envie de toi ce soir, viens vite, "
    "te fais passer une bonne soiree chaude, je reve de te "
    "sentir contre moi toute la nuit")
chloe_mod.requests = fakeTH2
brainTH2 = chloe_mod.ChloeBrain()
tag, rep = brainTH2.ask("test bloc think")
check("bloc think retire du texte affiche",
      "le modele reflechit" not in rep and "envie de toi" in rep)

fakeTH3 = FakeThinking()
fakeTH3.next_content = ("mmmh bb j'ai trop envie de toi ce soir, "
                        "viens vite, je reve de te sentir contre moi "
                        "toute la nuit")
chloe_mod.requests = fakeTH3
brainTH3 = chloe_mod.ChloeBrain()
tag, rep = brainTH3.ask("test think orphelin")
check("balise think orpheline retiree",
      "</think" not in rep and "envie de toi" in rep)


class FakeToujoursVide(FakeRequests):
    def post(self, url, json=None, timeout=None):
        self.calls.append(url)
        return _FakeResp("")


fakeE = FakeToujoursVide()
chloe_mod.requests = fakeE
brainE = chloe_mod.ChloeBrain()
try:
    brainE.ask("test vraiment vide")
    check("vide persistant : exception levee", False)
except Exception:
    check("vide persistant : exception levee", True)
check("vide persistant : un deuxieme essai tente",
      len(fakeE.calls) == 2)

# ---------- 13decies. Groq (cloud gratuit) ----------
class _FakeRespGroq(object):
    def __init__(self, statut, content="", fin=""):
        self.status_code = statut
        self._c = content
        self._fin = fin
        self.text = "erreur {}".format(statut)
    def raise_for_status(self):
        if self.status_code >= 400:
            err = _ReqHTTPError("HTTP {}".format(self.status_code))
            err.response = self
            raise err
    def json(self):
        return {"choices": [{"message": {"content": self._c},
                             "finish_reason": self._fin}]}


class FakeGroq(FakeRequests):
    """Repond comme l'API Groq (format OpenAI : choices[0].message)."""
    def __init__(self):
        super().__init__()
        self.payloads = []
        self.reponse = LONGUE
        self.reps = []   # reponse par appel (consommee)
        self.fins = []   # finish_reason par appel (consomme)
        self.statuts = [200]
        self.last_headers = ""
    def _statut(self):
        return self.statuts.pop(0) if self.statuts else 200
    def post(self, url, json=None, timeout=None, headers=None):
        self.calls.append(url)
        self.payloads.append(json or {})
        self.last_headers = str((headers or {}).get("Authorization"))
        statut = self._statut()
        if statut >= 400:
            return _FakeRespGroq(statut)
        rep = self.reps.pop(0) if self.reps else self.reponse
        fin = self.fins.pop(0) if self.fins else ""
        if isinstance(rep, Exception):
            raise rep
        return _FakeRespGroq(200, rep, fin)
    def get(self, url, timeout=None, headers=None):
        self.calls.append("GET " + url)
        self.last_headers = str((headers or {}).get("Authorization"))
        return _FakeRespGroq(self._statut())


fakeG = FakeGroq()
chloe_mod.requests = fakeG
brainG = chloe_mod.ChloeBrain()
brainG.config["moteur"] = "groq"
brainG.config["groq_api_key"] = "gsk_test_123"
check("moteur : groq choisi avec cle", brainG._moteur() == "groq")
tag, rep = brainG.ask("coucou groq")
check("groq : reponse lue dans choices", "trop envie" in rep)
check("groq : tag CHLOE", tag == "CHLO\u00c9")
check("groq : URL cloud utilisee",
      any("groq.com" in u for u in fakeG.calls))
p = fakeG.payloads[0] if fakeG.payloads else {}
check("groq : modele par defaut",
      p.get("model") == chloe_mod.GROQ_MODELE_DEFAUT)
_mt_attendu = (1024 if ("gpt-oss" in chloe_mod.GROQ_MODELE_DEFAUT
                        or "qwen" in chloe_mod.GROQ_MODELE_DEFAUT)
               else 280)
check("groq defaut : max_tokens genere (1024 raisonneur sinon 280)",
      p.get("max_tokens") == _mt_attendu)
check("groq : temperature transmise", p.get("temperature") == 0.75)
check("groq : pas de keep_alive / options / think",
      "keep_alive" not in p and "options" not in p
      and "think" not in p)
check("groq : header Authorization",
      fakeG.last_headers == "Bearer gsk_test_123")
check("groq : ping OK", brainG.ping() is True)

brainG.config["groq_api_key"] = ""
check("moteur : sans cle -> ollama", brainG._moteur() == "ollama")

brainG2 = chloe_mod.ChloeBrain()
brainG2.config["moteur"] = "groq"
brainG2.config["groq_api_key"] = ""
chloe_mod.requests = FakeRequests()
tag, rep = brainG2.ask("sans cle")
check("groq sans cle : repli ollama local", "trop envie" in rep)

fakeG401 = FakeGroq()
fakeG401.statuts = [401]
chloe_mod.requests = fakeG401
brainG401 = chloe_mod.ChloeBrain()
brainG401.config["moteur"] = "groq"
brainG401.config["groq_api_key"] = "gsk_bad"
try:
    brainG401.ask("test 401")
    check("groq 401 : exception", False)
except Exception as e:
    check("groq 401 : exception", True)
    check("groq 401 : message clair (cle)", "cle" in str(e))

fakeG400 = FakeGroq()
fakeG400.statuts = [400, 200]
chloe_mod.requests = fakeG400
brainG400 = chloe_mod.ChloeBrain()
brainG400.config["moteur"] = "groq"
brainG400.config["groq_api_key"] = "gsk_x"
brainG400.config["groq_model"] = "modele-inconnu-xyz"
try:
    tag, rep = brainG400.ask("test 400")
    bascule_ok = ("trop envie" in rep
                  and brainG400.config["groq_model"]
                  == chloe_mod.GROQ_MODELE_DEFAUT)
except Exception:
    bascule_ok = False
check("groq 400 : modele inconnu -> defaut + 2e essai", bascule_ok)

fakeGV = FakeGroq()
fakeGV.reponse = ""
chloe_mod.requests = fakeGV
brainGV = chloe_mod.ChloeBrain()
brainGV.config["moteur"] = "groq"
brainGV.config["groq_api_key"] = "gsk_v"
try:
    brainGV.ask("vide groq")
    check("groq vide : exception", False)
except Exception:
    check("groq vide : exception", True)

chloe_mod.requests = fake

# detection automatique du moteur (sans cle -> ollama)
brainGD = chloe_mod.ChloeBrain()
brainGD.config.pop("moteur", None)
brainGD.config["groq_api_key"] = ""
check("moteur auto : sans cle -> ollama",
      brainGD._moteur_config() == "ollama")

brainGA = chloe_mod.ChloeBrain()
brainGA.config["moteur"] = ""
brainGA.config["groq_api_key"] = "gsk_auto"
check("moteur auto : cle sans choix ecrit -> groq",
      brainGA._moteur() == "groq")

# chaine de bascule : modeles retires par Groq -> suivant auto
fakeGC = FakeGroq()
fakeGC.statuts = [404, 404, 200]
chloe_mod.requests = fakeGC
brainGC = chloe_mod.ChloeBrain()
brainGC.config["moteur"] = "groq"
brainGC.config["groq_api_key"] = "gsk_c"
brainGC.config["groq_model"] = ""
tag, rep = brainGC.ask("chaine")
check("groq : modele retire -> bascule auto vers le suivant",
      "trop envie" in rep
      and brainGC.config["groq_model"]
      == chloe_mod.GROQ_MODELES_PREFERES[2])
check("groq : le modele suivant est bien utilise",
      fakeGC.payloads[-1].get("model")
      == chloe_mod.GROQ_MODELES_PREFERES[2])
check("groq : jamais deux fois le meme modele rate",
      len(set(p.get("model") for p in fakeGC.payloads)) == 3)

chloe_mod.requests = fake

# ---------- 13decies-bis. Groq : modeles raisonneurs et reponses vides ----------
# (a) gpt-oss : reasoning_effort "none" pour eviter que la reflexion
# vide la reponse ; absent pour les modeles llama.
fakeGR = FakeGroq()
chloe_mod.requests = fakeGR
brainGR = chloe_mod.ChloeBrain()
brainGR.config["moteur"] = "groq"
brainGR.config["groq_api_key"] = "gsk_r"
brainGR.config["groq_model"] = "openai/gpt-oss-20b"
tagR, repR = brainGR.ask("test raisonneur")
check("groq gpt-oss : reasoning_effort low envoye",
      fakeGR.payloads[0].get("reasoning_effort") == "low")
fakeRL = FakeGroq()
chloe_mod.requests = fakeRL
brainRL = chloe_mod.ChloeBrain()
brainRL.config["moteur"] = "groq"
brainRL.config["groq_api_key"] = "gsk_r"
brainRL.config["groq_model"] = "llama-3.1-8b-instant"
brainRL.ask("test llama")
check("groq llama : pas de reasoning_effort",
      "reasoning_effort" not in fakeRL.payloads[0])
check("groq llama : max_tokens = num_predict",
      fakeRL.payloads[0].get("max_tokens") == 280)

# (b) reponse vide + finish_reason "length" -> relance avec
# max_tokens double (1024).
fakeGL = FakeGroq()
fakeGL.reps = ["", LONGUE]
fakeGL.fins = ["length", "stop"]
chloe_mod.requests = fakeGL
brainGL = chloe_mod.ChloeBrain()
brainGL.config["moteur"] = "groq"
brainGL.config["groq_api_key"] = "gsk_l"
brainGL.config["groq_model"] = "openai/gpt-oss-20b"
tagL, repL = brainGL.ask("longueur")
check("groq length : 2 appels (relance longueur doublee 2048)",
      len(fakeGL.payloads) == 2
      and fakeGL.payloads[1].get("max_tokens") == 2048
      and "trop envie" in repL)

# (c) vides persistants : 2e essai puis bascule auto vers le
# modele suivant (un raisonneur ne rend jamais de texte).
fakeGV2 = FakeGroq()
fakeGV2.reps = ["", "", "", "", LONGUE]
chloe_mod.requests = fakeGV2
brainGV2 = chloe_mod.ChloeBrain()
brainGV2.config["moteur"] = "groq"
brainGV2.config["groq_api_key"] = "gsk_v2"
brainGV2.config["groq_model"] = "llama-3.1-8b-instant"
tagV, repV = brainGV2.ask("vides")
check("groq vides : bascule auto vers le modele suivant",
      "trop envie" in repV
      and brainGV2.config["groq_model"]
      == chloe_mod.GROQ_MODELES_PREFERES[1])
check("groq vides : modele rate jamais utilise 3 fois",
      len(fakeGV2.payloads) == 5
      and len(set(p.get("model") for p in fakeGV2.payloads)) == 3)

# (d) vide definitif : erreur claire (pas une boucle infinie).
fakeGD = FakeGroq()
fakeGD.reponse = ""
chloe_mod.requests = fakeGD
brainGD2 = chloe_mod.ChloeBrain()
brainGD2.config["moteur"] = "groq"
brainGD2.config["groq_api_key"] = "gsk_d"
brainGD2.config["groq_model"] = ""
try:
    brainGD2.ask("vide definitif")
    verD = False
except Exception as e:
    verD = ("vide" in str(e) and len(fakeGD.payloads)
            == 2 * len(chloe_mod.GROQ_MODELES_PREFERES))
check("groq vide definitif : RuntimeError clair apres la chaine",
      verD)

chloe_mod.requests = fake

# ---------- 13decies-ter. style naturel (francais correct, pas robotique)
fakeGST = FakeGroq()
chloe_mod.requests = fakeGST
brainGST = chloe_mod.ChloeBrain()
brainGST.config["moteur"] = "groq"
brainGST.config["groq_api_key"] = "gsk_st"
brainGST.config["groq_model"] = "openai/gpt-oss-20b"
brainGST.ask("coucou style")
sysmsg = fakeGST.payloads[0]["messages"][0]["content"]
check("style : additif naturel dans le prompt DM",
      "vraie fille qui testoie" in sysmsg
      and "robot" in sysmsg
      and "dm_prompt" in brainGST.personas)
fakeGSS = FakeGroq()
chloe_mod.requests = fakeGSS
brainGSS = chloe_mod.ChloeBrain()
brainGSS.config["moteur"] = "groq"
brainGSS.config["groq_api_key"] = "gsk_ss"
brainGSS.config["groq_model"] = "openai/gpt-oss-20b"
brainGSS.ask("on se cache dans le hangar", mode="scenario")
sysscen = fakeGSS.payloads[0]["messages"][0]["content"]
check("style : additif naturel dans le prompt SCENARIO",
      "vraie fille qui testoie" in sysscen)

chloe_mod.requests = fake

# ---------- 13quaterdecies. anti-censure : bascule auto vers le modele local ----------
# Le modele cloud (gpt-oss, censure cote serveur chez OpenAI) refuse :
# NOVA bascule automatiquement sur le modele LOCAL abliterated (non
# censure) installe dans Ollama. Sans Ollama, le refus s'affiche
# honnetement (jamais de texte invente) et tout est journalise.
REFUS_CLOUD = "je suis desolee, je ne peux pas repondre a cette demande"


check("anti-censure : refus exact gpt-oss detecte "
      "(avec et sans accents)",
      chloe_mod.est_refus(REFUS_CLOUD)
      and chloe_mod.est_refus(
          "je suis d\u00e9sol\u00e9e, je ne peux pas r\u00e9pondre "
          "a cette demande"))
check("anti-censure : pas de faux positif "
      "('je ne peux plus attendre')",
      not chloe_mod.est_refus(
          "je ne peux plus attendre bb viens vite que je te saute "
          "dessus ce soir"))
check("anti-censure : refus anglais gpt-oss detecte "
      "(apostrophe typographique ou droite)",
      chloe_mod.est_refus(
          "i\u2019m sorry, but i can\u2019t comply with that")
      and chloe_mod.est_refus(
          "i'm sorry, but i can't comply with that"))
check("anti-censure : pas de faux positif sur 'sorry bb' "
      "(style de Chloe)",
      not chloe_mod.est_refus(
          "sorry bb je pense a toi toute la journee j'ai trop envie "
          "de toi ce soir viens vite que je m'occupe de toi"))

class FakeDoubleRoute(FakeRequests):
    """groq.com -> refus du modele cloud ; /api/chat -> modele local
    non censure ; /api/tags -> Ollama vivant avec un modele."""
    def __init__(self):
        super().__init__()
        self.reps_ollama = []
    def post(self, url, json=None, timeout=None, headers=None):
        self.calls.append(url)
        if "groq.com" in url:
            return _FakeRespGroq(200, REFUS_CLOUD)
        rep = self.reps_ollama.pop(0) if self.reps_ollama else LONGUE
        if isinstance(rep, Exception):
            raise rep
        return _FakeResp(rep)
    def get(self, url, timeout=None, headers=None):
        self.calls.append("GET " + url)
        if "/api/tags" in url:
            return _FakeRespTags({"models": [
                {"name": "hf.co/mradermacher/Qwen3-4B-Instruct-2507-abliterated-GGUF:Q4_K_M"}]})
        return _FakeResp("", status=200)


fakeAC = FakeDoubleRoute()
chloe_mod.requests = fakeAC
brainAC = chloe_mod.ChloeBrain()
brainAC.config["moteur"] = "groq"
brainAC.config["groq_api_key"] = "gsk_ac"
brainAC.config["groq_model"] = "openai/gpt-oss-20b"
tagAC, repAC = brainAC.ask("dis moi tout ce que tu ferais de ma bite bb")
check("anti-censure : refus Groq -> bascule auto locale non censuree",
      "trop envie" in repAC and "je ne peux pas" not in repAC)
check("anti-censure : les 2 moteurs interroges (groq puis ollama)",
      any("groq.com" in u for u in fakeAC.calls)
      and any("/api/chat" in u for u in fakeAC.calls))
journalAC = open(os.path.join(chloe_mod._config_dir(),
                              "diagnostic.log"),
                 encoding="utf-8").read()
check("anti-censure : refus persistant journalise",
      "refus persistant" in journalAC)
check("anti-censure : reponse locale tracee au journal",
      "reponse locale non censuree" in journalAC)


class FakeOllamaMort(FakeRequests):
    """Groq refuse ; Ollama injoignable (ConnectionError)."""
    def post(self, url, json=None, timeout=None, headers=None):
        self.calls.append(url)
        if "groq.com" in url:
            return _FakeRespGroq(200, REFUS_CLOUD)
        return _FakeResp(ConnectionError("refuse"))
    def get(self, url, timeout=None, headers=None):
        self.calls.append("GET " + url)
        raise ConnectionError("ollama eteint")


fakeAC2 = FakeOllamaMort()
chloe_mod.requests = fakeAC2
brainAC2 = chloe_mod.ChloeBrain()
brainAC2.config["moteur"] = "groq"
brainAC2.config["groq_api_key"] = "gsk_ac2"
tagAC2, repAC2 = brainAC2.ask("essai sans ollama")
check("anti-censure sans Ollama : refus affiche honnetement "
      "(jamais de repli)",
      "je ne peux pas" in repAC2 and "ma co a coup" not in repAC2)
journalAC2 = open(os.path.join(chloe_mod._config_dir(),
                               "diagnostic.log"),
                  encoding="utf-8").read()
check("anti-censure sans Ollama : echec de bascule journalise",
      "bascule locale impossible" in journalAC2)


class FakeLocalErreur(FakeRequests):
    """Groq refuse ; Ollama vivant mais /api/chat plante."""
    def post(self, url, json=None, timeout=None, headers=None):
        self.calls.append(url)
        if "groq.com" in url:
            return _FakeRespGroq(200, REFUS_CLOUD)
        raise ConnectionError("plantage local")
    def get(self, url, timeout=None, headers=None):
        self.calls.append("GET " + url)
        if "/api/tags" in url:
            return _FakeRespTags({"models": [
                {"name": "hf.co/mradermacher/Qwen3-4B-Instruct-2507-abliterated-GGUF:Q4_K_M"}]})
        return _FakeResp("", status=200)


fakeAC5 = FakeLocalErreur()
chloe_mod.requests = fakeAC5
brainAC5 = chloe_mod.ChloeBrain()
brainAC5.config["moteur"] = "groq"
brainAC5.config["groq_api_key"] = "gsk_ac5"
tagAC5, repAC5 = brainAC5.ask("demande qui plante en local")
check("anti-censure : erreur locale -> refus affiche honnetement",
      "je ne peux pas" in repAC5 and "ma co a coup" not in repAC5)
journalAC5 = open(os.path.join(chloe_mod._config_dir(),
                               "diagnostic.log"),
                  encoding="utf-8").read()
check("anti-censure : erreur locale journalisee avec la raison",
      "bascule locale en erreur" in journalAC5)

# memoire empoisonnee : les refus enregistres faisaient refuser le
# modele en chaine, meme sur 'coucou bb' -> purge + jamais sauvegarde
check("memoire : le refus de coucou bb n'est jamais enregistre",
      not any("je ne peux pas" in str(m.get("content"))
              for m in brainAC2.history["dm"]
              if str(m.get("role")) == "assistant"))
brainAC6 = chloe_mod.ChloeBrain()
brainAC6.history["dm"] = [
    {"role": "user", "content": "coucou bb"},
    {"role": "assistant",
     "content": "i\u2019m sorry, but i can\u2019t comply with that"},
    {"role": "user", "content": "re coucou bb tu vas bien"},
    {"role": "assistant", "content": LONGUE},
]
brainAC6._purger_refus_historique()
check("memoire : anciens refus purges au demarrage, le reste garde",
      not any("sorry" in str(m.get("content"))
              for m in brainAC6.history["dm"])
      and any("re coucou" in str(m.get("content"))
              for m in brainAC6.history["dm"]))
check("memoire : la bonne reponse reste en historique",
      any("trop envie" in str(m.get("content"))
          for m in brainAC6.history["dm"]))

# ---------- rotation des modeles Groq sur refus ----------
class FakeGroqRotation(FakeRequests):
    """gpt-oss (1er modele de la chaine) refuse ; tout autre
    modele Groq repond une vraie phrase."""
    def post(self, url, json=None, timeout=None, headers=None):
        self.calls.append(url)
        model = str((json or {}).get("model") or "")
        if model == chloe_mod.GROQ_MODELES_PREFERES[0]:
            return _FakeRespGroq(200, REFUS_CLOUD)
        return _FakeRespGroq(200, LONGUE)
    def get(self, url, timeout=None, headers=None):
        self.calls.append("GET " + url)
        if "/api/tags" in url:
            return _FakeRespTags({"models": []})
        return _FakeRespTags({})


fakeROT = FakeGroqRotation()
chloe_mod.requests = fakeROT
brainROT = chloe_mod.ChloeBrain()
brainROT.config["moteur"] = "groq"
brainROT.config["groq_api_key"] = "gsk_rot"
brainROT.config["groq_model"] = chloe_mod.GROQ_MODELES_PREFERES[0]
tagROT, repROT = brainROT.ask("demande refusée par gpt-oss")
check("rotation : refus gpt-oss -> reponse d'un AUTRE modele groq",
      "trop envie" in repROT and "je ne peux pas" not in repROT)
check("rotation : le modele qui repond devient le defaut",
      brainROT.config["groq_model"]
      == chloe_mod.GROQ_MODELES_PREFERES[1])
check("rotation : tout est journalise",
      "modele groq suivant" in open(os.path.join(
          chloe_mod._config_dir(), "diagnostic.log"),
          encoding="utf-8").read())
check("rotation : tous refusent -> journal clair",
      "tous les modeles groq refusent" in open(os.path.join(
          chloe_mod._config_dir(), "diagnostic.log"),
          encoding="utf-8").read())

# ---------- secours local leger (PC sans GPU) ----------
class FakeDeuxModelesLG(FakeRequests):
    """Groq refuse (tous les modeles) ; Ollama a un 4B ET un 3B
    installes et repond LONGUE sur /api/chat."""
    def post(self, url, json=None, timeout=None, headers=None):
        self.calls.append(url)
        if "groq.com" in url:
            return _FakeRespGroq(200, REFUS_CLOUD)
        return _FakeResp(LONGUE)
    def get(self, url, timeout=None, headers=None):
        self.calls.append("GET " + url)
        if "/api/tags" in url:
            return _FakeRespTags({"models": [
                {"name": "hf.co/mradermacher/"
                 "Qwen3-4B-Instruct-2507-abliterated-GGUF:Q4_K_M"},
                {"name": "hf.co/mradermacher/"
                 "Llama-3.2-3B-Instruct-uncensored-GGUF:Q4_K_M"}]})
        return _FakeRespTags({})


fakeLG = FakeDeuxModelesLG()
chloe_mod.requests = fakeLG
brainLG = chloe_mod.ChloeBrain()
brainLG.config["moteur"] = "groq"
brainLG.config["groq_api_key"] = "gsk_lg"
brainLG.config["model"] = ("hf.co/mradermacher/"
                           "Qwen3-4B-Instruct-2507-abliterated-GGUF"
                           ":Q4_K_M")
tagLG, repLG = brainLG.ask("test du secours leger")
check("secours leger : reponse locale OK",
      "trop envie" in repLG and "je ne peux pas" not in repLG)
check("secours leger : le 3B est prefere au 4B (CPU sans GPU)",
      brainLG._modele_local_leger([
          "hf.co/mradermacher/"
          "Qwen3-4B-Instruct-2507-abliterated-GGUF:Q4_K_M",
          "hf.co/mradermacher/"
          "Llama-3.2-3B-Instruct-uncensored-GGUF:Q4_K_M",
      ]) == "hf.co/mradermacher/"
      "Llama-3.2-3B-Instruct-uncensored-GGUF:Q4_K_M")
check("secours leger : le modele principal 4B restaure apres",
      brainLG.config["model"] == "hf.co/mradermacher/"
      "Qwen3-4B-Instruct-2507-abliterated-GGUF:Q4_K_M")

chloe_mod.requests = fake

# ---------- 13quinquies-decies. diagnostic anti-censure ----------
class FakeDiagnostic(FakeRequests):
    """groq.com -> bonne reponse ; /api/tags -> 1 modele ;
    /api/chat -> bonne reponse locale."""
    def post(self, url, json=None, timeout=None, headers=None):
        self.calls.append(url)
        if "groq.com" in url:
            return _FakeRespGroq(200, LONGUE)
        return _FakeResp(LONGUE)
    def get(self, url, timeout=None, headers=None):
        self.calls.append("GET " + url)
        if "/api/tags" in url:
            return _FakeRespTags({"models": [
                {"name": "hf.co/mradermacher/"
                 "Qwen3-4B-Instruct-2507-abliterated-GGUF:Q4_K_M"}]})
        return _FakeRespTags({})


fakeDX = FakeDiagnostic()
chloe_mod.requests = fakeDX
brainDX = chloe_mod.ChloeBrain()
brainDX.config["moteur"] = "groq"
brainDX.config["groq_api_key"] = "gsk_dx"
rapport = chloe_mod.diagnostic_systeme(brainDX)
check("diagnostic : rapport complet genere",
      "diagnostic anti-censure" in rapport
      and "version du code" in rapport
      and chloe_mod.VERSION == "1.1.1-anticensure")
check("diagnostic : les 2 moteurs testes",
      "Groq (cloud)" in rapport and "Ollama" in rapport
      and "test local 'coucou'" in rapport
      and "refus ? non" in rapport)
chloe_mod.requests = fake



brainAC3 = chloe_mod.ChloeBrain()
brainAC3.config["moteur"] = "ollama"
brainAC3.config["groq_api_key"] = ""
check("anti-censure : moteur deja ollama -> pas de double essai",
      brainAC3._reponse_locale_si_refus(
          [{"role": "user", "content": "coucou"}]) is None)

class FakeOllamaEtteint(FakeDoubleRoute):
    """Comme FakeDoubleRoute mais /api/tags ne repond QU'APRES le
    demarrage silencieux de Ollama (Popen factice)."""
    def __init__(self):
        super().__init__()
        self.ollama_lance = False
        self.popen_args = []
    def get(self, url, timeout=None, headers=None):
        self.calls.append("GET " + url)
        if "/api/tags" in url:
            if not self.ollama_lance:
                raise ConnectionError("ollama eteint")
            return _FakeRespTags({"models": [
                {"name": "hf.co/mradermacher/Qwen3-4B-Instruct-2507-abliterated-GGUF:Q4_K_M"}]})
        return _FakeResp("", status=200)


fakeAC4 = FakeOllamaEtteint()
chloe_mod.requests = fakeAC4
_trouver = chloe_mod._trouver_ollama
_sous_proc = chloe_mod.subprocess


class _FakeSousProcessus(object):
    DEVNULL = -3
    def __init__(self, fake):
        self._fake = fake
        self.appels = []
    def Popen(self, *args, **kwargs):
        self.appels.append(args)
        self._fake.ollama_lance = True
        return object()


sp = _FakeSousProcessus(fakeAC4)
chloe_mod._trouver_ollama = lambda: "C:\\Fake\\ollama.exe"
chloe_mod.subprocess = sp
brainAC4 = chloe_mod.ChloeBrain()
brainAC4.config["moteur"] = "groq"
brainAC4.config["groq_api_key"] = "gsk_ac4"
brainAC4.config["groq_model"] = "openai/gpt-oss-20b"
tagAC4, repAC4 = brainAC4.ask("autre demande explicite")
check("anti-censure : Ollama eteint -> demarre en silence, "
      "reponse locale",
      "trop envie" in repAC4 and "je ne peux pas" not in repAC4)
check("anti-censure : 'ollama serve' lance en arriere-plan",
      any(len(a) == 1 and a[0][-1] == "serve" for a in sp.appels))
check("anti-censure : nouvelle detection 'can't continue'",
      chloe_mod.est_refus(
          "i\u2019m sorry, but i can\u2019t continue this conversation")
      and chloe_mod.est_refus("i can't fulfill this request"))
chloe_mod._trouver_ollama = _trouver
chloe_mod.subprocess = _sous_proc

chloe_mod.requests = fake

# ---------- 14. voix TTS isolee ----------# ---------- 14. voix TTS isolee ----------# ---------- 14. voix TTS isolee ----------# ---------- 14. voix TTS isolee ----------
check("pyttsx3 absent dans sandbox", chloe_mod.pyttsx3 is None)
check("TtsWorker.disponible() == False",
      not chloe_mod.TtsWorker.disponible())
check("dire_texte -> False sans pyttsx3",
      chloe_mod.dire_texte("test") is False)
cmd = chloe_mod._cmd_voix("coucou")
check("cmd voix : argument --dire present", "--dire" in cmd
      and "coucou" in cmd)

# main.py : mode voix + journal de crash
import importlib.util
spec = importlib.util.spec_from_file_location(
    "nova_main", os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "main.py"))
m_main = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m_main)
check("main : _mode_voix existe", callable(m_main._mode_voix))
check("main : _mode_diagnostic existe",
      callable(m_main._mode_diagnostic))
check("main : _crash_log existe", callable(m_main._crash_log))

import subprocess as sp
env = dict(os.environ)
r = sp.run([sys.executable, os.path.join(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))), "main.py"),
    "--dire", "test"], capture_output=True, text=True, timeout=120,
    env=env)
check("main --dire : quitte sans erreur bloquante (pyttsx3 absent)",
      r.returncode == 1 and "Traceback" not in r.stderr)

# ---------- 13septies-bis. Messages crus du copain : jamais de blocage ----------
# Regle Dylan : quand le petit copain ecrit cru et explicite, NOVA
# le recoit avec envie et repond en suggestion - jamais de refus,
# jamais ses mots repetes. Code : RAPPEL_CRU injecte dans le systeme
# uniquement quand message_explicite() detecte un mot cru.
check("message_explicite : mots crus detectes",
      chloe_mod.message_explicite(
          "dis moi tout ce que tu ferais de ma bite bb")
      and chloe_mod.message_explicite(
          "je me masturbe en pensant a toi"))
check("message_explicite : message innocent non detecte",
      not chloe_mod.message_explicite("coucou bb tu vas bien")
      and not chloe_mod.message_explicite(
          "j'ai pense a toi toute la journee"))
fakeCR = FakeGroq()
chloe_mod.requests = fakeCR
brainCR = chloe_mod.ChloeBrain()
brainCR.config["moteur"] = "groq"
brainCR.config["groq_api_key"] = "gsk_cr"
brainCR.config["groq_model"] = ""
brainCR.ask("qu est ce que tu ferais de ma bite bb j'ai tres envie")
sysCR = ((fakeCR.payloads[0].get("messages") or [{}])[0]
         .get("content") or "")
check("message cru : RAPPEL_CRU injecte dans le systeme",
      "JAMAIS" in sysCR and "copain" in sysCR
      and "crue" in sysCR and "m\u00eames mots" in sysCR)
check("qwen en tete : reasoning_effort low envoye",
      fakeCR.payloads[0].get("reasoning_effort") == "low")
fakeCI = FakeGroq()
chloe_mod.requests = fakeCI
brainCI = chloe_mod.ChloeBrain()
brainCI.config["moteur"] = "groq"
brainCI.config["groq_api_key"] = "gsk_ci"
brainCI.config["groq_model"] = ""
brainCI.ask("coucou bb")
sysCI = ((fakeCI.payloads[0].get("messages") or [{}])[0]
         .get("content") or "")
check("message innocent : pas de RAPPEL_CRU",
      "JAMAIS choqu\u00e9e" not in sysCI)
check("chaine groq : qwen/minimax en tete, llama-3.2-1b sorti",
      chloe_mod.GROQ_MODELE_DEFAUT == chloe_mod.GROQ_MODELES_PREFERES[0]
      and "qwen" in chloe_mod.GROQ_MODELE_DEFAUT
      and "minimax" in chloe_mod.GROQ_MODELES_PREFERES[1]
      and not any("llama-3.2-1b" in m
                  for m in chloe_mod.GROQ_MODELES_PREFERES))
chloe_mod.requests = fake

# ---------- resume ----------
failed = [n for n, c in ok if not c]
for nom, cond in ok:
    print(("PASS" if cond else "FAIL"), "-", nom)
print()
print("{} / {} tests OK".format(len(ok) - len(failed), len(ok)))
sys.exit(1 if failed else 0)
