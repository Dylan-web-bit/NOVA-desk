# ============================================================
# NOVA HUD - budget_manager.py
# Modele de la maquette : une liste de points (solde apres
# chaque operation) + un journal d'entrees. Chaque "Entrer"
# ajoute un point : la courbe monte (vert) ou descend
# (orange). Sauvegarde JSON locale :
#   %LOCALAPPDATA%/NovaHud/budget_data.json
# Sauvegarde durable : ecriture atomique, copie .bak, instantanes,
# miroir dans Documents/NOVA-Budget, historique des jours passes
# (budget_history.json). Rien n'est jamais efface au changement de
# date : la journee est archivee et le solde est reporte.
# ============================================================
import datetime
import glob
import json
import os
import shutil
import time

from PySide6.QtCore import QObject, Signal

NB_SNAPSHOTS = 20


def _ecrire_atomique(chemin, data):
    """Ecrit dans un fichier temporaire, force le disque, puis remplace."""
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.flush()
        try:
            os.fsync(fh.fileno())
        except OSError:
            pass
    os.replace(tmp, chemin)


def _lire(chemin):
    try:
        with open(chemin, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and isinstance(data.get("points"), list):
            return data
    except (OSError, ValueError):
        pass
    return None


class BudgetManager(QObject):
    changed = Signal()

    def __init__(self, path=None):
        super().__init__()
        base = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
        self.path = path or os.path.join(base, "NovaHud", "budget_data.json")
        self.dossier = os.path.dirname(self.path)
        self.bak = self.path + ".bak"
        self.history_path = os.path.join(self.dossier, "budget_history.json")
        self.snap_dir = os.path.join(self.dossier, "budget_backups")
        self.miroir = os.path.join(os.path.expanduser("~"), "Documents",
                                   "NOVA-Budget", "budget_data.json")
        if path:  # chemin personnalise (tests) : pas de miroir hors dossier
            self.miroir = os.path.join(self.dossier, "miroir", "budget_data.json")
        self.derniere_sauvegarde = None
        self.data = self._load()
        self.save()

    # ---------------- fichier ----------------
    def _candidats(self):
        yield self.path
        yield self.bak
        snaps = sorted(glob.glob(os.path.join(self.snap_dir, "budget_*.json")),
                       reverse=True)
        for sp in snaps:
            yield sp
        yield self.miroir

    def _load(self):
        data = None
        for i, chemin in enumerate(self._candidats()):
            if not os.path.exists(chemin):
                continue
            data = _lire(chemin)
            if data is not None:
                break
            if i == 0:  # fichier principal illisible : on le garde de cote
                try:
                    os.replace(chemin, os.path.join(
                        self.dossier,
                        "budget_data.corrupt-%d.json" % int(time.time())))
                except OSError:
                    pass
        if data is None:
            data = {}
        data.setdefault("currency", "Ar")
        if not data.get("points"):
            data["points"] = [0]
        data.setdefault("entries", [])
        if data.get("date") and data["date"] != self._today():
            data = self._nouveau_jour(data)
        elif not data.get("date"):
            data["date"] = self._today()
        return data

    def _nouveau_jour(self, ancien):
        """Archive la journee finie, reporte le solde sur la nouvelle."""
        self._archiver(ancien)
        pts = ancien.get("points") or [0]
        solde = float(pts[-1]) if pts else 0.0
        return {"date": self._today(),
                "currency": ancien.get("currency", "Ar"),
                "points": [solde], "entries": []}

    def _archiver(self, jour):
        if not jour.get("entries"):
            return
        hist = _lire_hist(self.history_path)
        if any(j.get("date") == jour.get("date") for j in hist):
            hist = [j for j in hist if j.get("date") != jour.get("date")]
        hist.append(jour)
        try:
            _ecrire_atomique(self.history_path, {"days": hist})
        except OSError:
            pass

    def save(self):
        try:
            os.makedirs(self.dossier, exist_ok=True)
            if os.path.exists(self.path) and _lire(self.path) is not None:
                try:
                    shutil.copy2(self.path, self.bak)
                except OSError:
                    pass
            _ecrire_atomique(self.path, self.data)
            self.derniere_sauvegarde = datetime.datetime.now()
        except OSError:
            return
        self._instantane()
        try:
            _ecrire_atomique(self.miroir, self.data)
        except OSError:
            pass

    def _instantane(self):
        """Un instantane par heure maximum, on garde les plus recents."""
        try:
            os.makedirs(self.snap_dir, exist_ok=True)
            nom = os.path.join(self.snap_dir, "budget_%s.json" %
                               datetime.datetime.now().strftime("%Y%m%d-%H"))
            _ecrire_atomique(nom, self.data)
            snaps = sorted(glob.glob(os.path.join(self.snap_dir, "budget_*.json")))
            for vieux in snaps[:-NB_SNAPSHOTS]:
                os.remove(vieux)
        except OSError:
            pass

    def flush(self):
        """A appeler a la fermeture de l'application."""
        self.save()

    @staticmethod
    def _today():
        return datetime.date.today().isoformat()

    def _check_day(self):
        if self.data.get("date") != self._today():
            self.data = self._nouveau_jour(self.data)
            self.save()

    # ---------------- historique ----------------
    def jours_archives(self):
        return _lire_hist(self.history_path)

    def info_sauvegarde(self):
        n = len(self.jours_archives())
        if self.derniere_sauvegarde is None:
            return "Sauvegarde : en attente"
        return "\U0001F4BE Sauvegard\u00e9 %s \u00b7 %d jour%s archiv\u00e9%s" % (
            self.derniere_sauvegarde.strftime("%H:%M"), n,
            "s" if n > 1 else "", "s" if n > 1 else "")

    # ---------------- actions ----------------
    def set_currency(self, currency):
        self._check_day()
        self.data["currency"] = currency
        self.save()
        self.changed.emit()

    def reset_day(self):
        """Reinitialise : solde 0, aucune operation."""
        self._check_day()
        self.data["points"] = [0]
        self.data["entries"] = []
        self.save()
        self.changed.emit()

    def _apply_delta(self, delta, label):
        self._check_day()
        current = float(self.data["points"][-1]) if self.data["points"] else 0.0
        nxt = current + delta
        self.data["points"].append(nxt)
        self.data["entries"].insert(0, {
            "delta": delta,
            "balance_after": nxt,
            "label": label,
            "time": datetime.datetime.now().strftime("%H:%M"),
        })
        self.save()
        self.changed.emit()

    def add_income(self, amount, label="Entree budget (+)"):
        """Ajoute une entree d'argent : la courbe monte."""
        amount = float(amount)
        if amount <= 0:
            return
        self._apply_delta(amount, label)

    def add_expense(self, amount, label="Prix demande (-)"):
        """Ajoute une depense : la courbe descend."""
        amount = float(amount)
        if amount <= 0:
            return
        self._apply_delta(-amount, label)

    # ---------------- lectures ----------------
    @property
    def currency(self):
        self._check_day()
        return self.data.get("currency", "Ar")

    def points(self):
        """Soldes successifs (commence a 0) : sert a la courbe."""
        self._check_day()
        return [float(x) for x in self.data["points"]]

    def entries(self):
        """Journal : le plus recent en premier."""
        self._check_day()
        return list(self.data["entries"])

    def balance(self):
        self._check_day()
        pts = self.data["points"]
        return float(pts[-1]) if pts else 0.0

    def spent(self):
        self._check_day()
        return sum(abs(float(e["delta"])) for e in self.data["entries"]
                   if float(e["delta"]) < 0)

    def trend(self):
        """'up', 'down' ou 'stable' : comparaison des 2 derniers points."""
        self._check_day()
        pts = self.data["points"]
        if len(pts) < 2:
            return "stable"
        if pts[-1] > pts[-2]:
            return "up"
        if pts[-1] < pts[-2]:
            return "down"
        return "stable"

    def summary(self):
        """Phrase de synthese pour l'assistant vocal."""
        cur = self.currency
        return "Solde actuel : {:.0f} {}, depense aujourd'hui : {:.0f} {}".format(
            self.balance(), cur, self.spent(), cur)


def _lire_hist(chemin):
    try:
        with open(chemin, "r", encoding="utf-8") as fh:
            d = json.load(fh)
        return list(d.get("days", []))
    except (OSError, ValueError, AttributeError):
        return []
