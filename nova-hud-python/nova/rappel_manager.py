# ============================================================
# NOVA HUD - rappel_manager.py
# Rappels : mots, phrases ou TABLEAUX que NOVA garde en memoire
# et affiche dans une petite bulle en haut au centre de l'ecran.
#
# 4 modes :
#   "note"        : pas d'heure, tu l'affiches toi-meme (bouton)
#   "une_fois"    : s'affiche une fois, a l'heure donnee
#   "chaque_jour" : s'affiche tous les jours a l'heure donnee
#   "demarrage"   : s'affiche a chaque lancement de NOVA
#
# Sauvegarde durable (meme principe que le budget) :
#   %LOCALAPPDATA%/NovaHud/rappels.json
# ecriture atomique + copie .bak + sauvegarde a CHAQUE changement
# et a la fermeture : rien n'est perdu si NOVA ou le PC s'eteint.
# Un rappel dont l'heure est passee pendant que NOVA etait ferme
# s'affiche au demarrage suivant (marque "manque").
# ============================================================
import datetime
import json
import os
import re
import shutil
import time
import uuid

from PySide6.QtCore import QObject, Signal

from nova.budget_manager import _ecrire_atomique

MODES = ("note", "une_fois", "chaque_jour", "demarrage")
LIBELLES = {
    "note": "Note (je l'affiche moi-même)",
    "une_fois": "Une fois, à l'heure",
    "chaque_jour": "Chaque jour, à l'heure",
    "demarrage": "À chaque démarrage de NOVA",
}
MODES_AVEC_HEURE = ("une_fois", "chaque_jour")
RETARD_MANQUE_MIN = 2      # au-dela, la bulle dit "manque a HH:MM"
REPORT_MIN = 10            # bouton "+10 min"


# ------------------------------------------------------------
# Outils purs (testables sans interface)
# ------------------------------------------------------------
def parse_heure(texte):
    """'9:05', '09:05', '9h05', '9h' -> (9, 5). None si invalide."""
    m = re.fullmatch(r"\s*(\d{1,2})\s*[:hH]\s*(\d{2})?\s*", texte or "")
    if not m:
        return None
    h = int(m.group(1))
    mi = int(m.group(2) or 0)
    if 0 <= h <= 23 and 0 <= mi <= 59:
        return h, mi
    return None


def prochaine_occurrence(h, mi, apres):
    """Prochaine date a h:mi STRICTEMENT apres `apres`."""
    cand = apres.replace(hour=h, minute=mi, second=0, microsecond=0)
    if cand <= apres:
        cand += datetime.timedelta(days=1)
    return cand


def detecter_tableau(texte):
    """Si le texte est un tableau (colonnes separees par tabulation,
    '|' ou ';' sur au moins 2 lignes), retourne une liste de lignes
    (listes de cellules). Sinon None."""
    lignes = [ln for ln in (texte or "").splitlines() if ln.strip()]
    if len(lignes) < 2:
        return None
    for sep in ("\t", "|", ";"):
        lignes_ok = []
        for ln in lignes:
            ln = ln.strip("\r\n")
            if sep == "|":
                ln = ln.strip().strip("|")
            lignes_ok.append([c.strip() for c in ln.split(sep)])
        if not all(len(r) >= 2 for r in lignes_ok):
            continue
        # ligne de separation markdown (|---|---|) : ignoree
        lignes_ok = [r for r in lignes_ok
                     if not all(re.fullmatch(r":?-{2,}:?", c) or c == ""
                                for c in r)]
        if len(lignes_ok) >= 2:
            largeur = max(len(r) for r in lignes_ok)
            return [r + [""] * (largeur - len(r)) for r in lignes_ok]
    return None


def extrait(texte, n=26):
    """Premiere ligne non vide, raccourcie (pour la liste)."""
    for ln in (texte or "").splitlines():
        if ln.strip():
            ln = ln.strip()
            return ln if len(ln) <= n else ln[:n - 1].rstrip() + "…"
    return "(vide)"


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S") if dt else ""


def _parse_iso(s):
    try:
        return datetime.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S")
    except (TypeError, ValueError):
        return None


def libelle_prochain(item, now=None):
    """'aujourd'hui 14:30', 'demain 09:00', '24/12 08:00' ou ''."""
    now = now or datetime.datetime.now()
    dt = _parse_iso(item.get("prochain"))
    if not dt or not item.get("actif"):
        return ""
    jours = (dt.date() - now.date()).days
    heure = dt.strftime("%H:%M")
    if jours <= 0:
        return "aujourd'hui " + heure
    if jours == 1:
        return "demain " + heure
    return dt.strftime("%d/%m ") + heure


def _normaliser(r):
    """Remet un rappel lu sur disque dans un etat sain."""
    if not isinstance(r, dict):
        return None
    texte = str(r.get("texte") or "")
    if not texte.strip():
        return None
    mode = r.get("mode") if r.get("mode") in MODES else "note"
    return {
        "id": str(r.get("id") or uuid.uuid4().hex[:8]),
        "texte": texte,
        "mode": mode,
        "heure": str(r.get("heure") or ""),
        "actif": bool(r.get("actif", True)),
        "prochain": str(r.get("prochain") or ""),
        "cree": str(r.get("cree") or _iso(datetime.datetime.now())),
    }


def _lire(chemin):
    try:
        with open(chemin, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and isinstance(data.get("rappels"), list):
            return data
    except (OSError, ValueError):
        pass
    return None


# ------------------------------------------------------------
# Gestionnaire
# ------------------------------------------------------------
class RappelManager(QObject):
    changed = Signal()          # la liste a change (rafraichir l'onglet)
    declenche = Signal(dict)    # un rappel doit s'afficher (bulle)

    def __init__(self, path=None):
        super().__init__()
        base = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
        self.path = path or os.path.join(base, "NovaHud", "rappels.json")
        self.bak = self.path + ".bak"
        self.dossier = os.path.dirname(self.path)
        self.items = self._charger()
        self._demarrage_fait = False
        self.save()

    # ---------------- fichier ----------------
    def _charger(self):
        data = None
        for i, chemin in enumerate((self.path, self.bak)):
            if not os.path.exists(chemin):
                continue
            data = _lire(chemin)
            if data is not None:
                break
            if i == 0:   # fichier principal illisible : mis de cote
                try:
                    os.replace(chemin, os.path.join(
                        self.dossier,
                        "rappels.corrupt-%d.json" % int(time.time())))
                except OSError:
                    pass
        if data is None:
            return []
        items = [_normaliser(r) for r in data.get("rappels", [])]
        return [r for r in items if r]

    def save(self):
        try:
            if os.path.exists(self.path):
                try:
                    shutil.copy2(self.path, self.bak)
                except OSError:
                    pass
            _ecrire_atomique(self.path,
                             {"version": 1, "rappels": self.items})
            return True
        except OSError:
            return False

    def flush(self):
        """A appeler a la fermeture de l'application."""
        self.save()

    # ---------------- lecture ----------------
    def liste(self):
        return list(self.items)

    def get(self, rid):
        for r in self.items:
            if r["id"] == rid:
                return r
        return None

    # ---------------- ecriture ----------------
    def _calculer_prochain(self, item, now):
        if item["mode"] in MODES_AVEC_HEURE and item["actif"]:
            hm = parse_heure(item["heure"])
            if hm:
                return _iso(prochaine_occurrence(hm[0], hm[1], now))
        return ""

    def enregistrer(self, rid, texte, mode, heure, actif=True, now=None):
        """Cree (rid=None) ou modifie un rappel.
        Retourne (ok, message, rappel)."""
        now = now or datetime.datetime.now()
        texte = (texte or "").strip("\n\r ")
        if not texte.strip():
            return False, "Écris d'abord un mot, une phrase ou un tableau.", None
        if mode not in MODES:
            mode = "note"
        heure = (heure or "").strip()
        if mode in MODES_AVEC_HEURE:
            hm = parse_heure(heure)
            if not hm:
                return False, "Heure invalide (exemple : 14:30).", None
            heure = "%02d:%02d" % hm
        else:
            heure = ""
        item = self.get(rid) if rid else None
        if item is None:
            item = {"id": uuid.uuid4().hex[:8], "cree": _iso(now)}
            self.items.append(item)
        item.update({"texte": texte, "mode": mode, "heure": heure,
                     "actif": bool(actif)})
        item["prochain"] = self._calculer_prochain(item, now)
        ok = self.save()
        self.changed.emit()
        return (ok, "Enregistré" if ok else
                "Enregistrement impossible sur le disque.", item)

    def supprimer(self, rid):
        n = len(self.items)
        self.items = [r for r in self.items if r["id"] != rid]
        if len(self.items) != n:
            self.save()
            self.changed.emit()
            return True
        return False

    def basculer(self, rid, actif, now=None):
        item = self.get(rid)
        if item is None:
            return False
        item["actif"] = bool(actif)
        item["prochain"] = self._calculer_prochain(
            item, now or datetime.datetime.now())
        self.save()
        self.changed.emit()
        return True

    def reporter(self, rid, minutes=REPORT_MIN, now=None):
        """Bouton '+10 min' de la bulle : re-affiche plus tard."""
        item = self.get(rid)
        if item is None:
            return False
        now = now or datetime.datetime.now()
        item["actif"] = True
        # Un report est ponctuel : le mode ne change pas (une note reste
        # une note, un rappel quotidien reprend ensuite son horaire).
        item["prochain"] = _iso(now + datetime.timedelta(minutes=minutes))
        self.save()
        self.changed.emit()
        return True

    # ---------------- declenchement ----------------
    @staticmethod
    def _charge(item, retard_min=0):
        return {"id": item["id"], "texte": item["texte"],
                "mode": item["mode"], "heure": item["heure"],
                "retard_min": max(0, int(retard_min))}

    def verifier(self, now=None):
        """Appele toutes les ~20 s : emet les rappels dont l'heure est
        arrivee. Retourne la liste des charges emises."""
        now = now or datetime.datetime.now()
        emis = []
        modifie = False
        for item in self.items:
            if not item["actif"]:
                continue
            dt = _parse_iso(item["prochain"])
            if dt is None or dt > now:
                continue
            retard = (now - dt).total_seconds() / 60.0
            emis.append(self._charge(item, retard))
            modifie = True
            if item["mode"] == "chaque_jour":
                hm = parse_heure(item["heure"])
                item["prochain"] = _iso(prochaine_occurrence(
                    hm[0], hm[1], now)) if hm else ""
            elif item["mode"] in ("note", "demarrage"):
                item["prochain"] = ""          # reste actif (report fini)
            else:                               # une_fois : termine
                item["actif"] = False
                item["prochain"] = ""
        if modifie:
            self.save()
            self.changed.emit()
        for c in emis:
            self.declenche.emit(c)
        return emis

    def au_demarrage(self, now=None):
        """Une seule fois par lancement : rappels manques pendant que
        NOVA etait ferme + rappels 'a chaque demarrage'."""
        if self._demarrage_fait:
            return []
        self._demarrage_fait = True
        now = now or datetime.datetime.now()
        emis = self.verifier(now)
        for item in self.items:
            if item["actif"] and item["mode"] == "demarrage":
                c = self._charge(item)
                emis.append(c)
                self.declenche.emit(c)
        return emis
