# ============================================================
# NOVA HUD - budget_manager.py
# Modele de la maquette : une liste de points (solde apres
# chaque operation) + un journal d'entrees. Chaque "Entrer"
# ajoute un point : la courbe monte (vert) ou descend
# (orange). Sauvegarde JSON locale :
#   %LOCALAPPDATA%/NovaHud/budget_data.json
# Reset automatique au changement de date.
# ============================================================
import datetime
import json
import os

from PySide6.QtCore import QObject, Signal


class BudgetManager(QObject):
    changed = Signal()

    def __init__(self, path=None):
        super().__init__()
        base = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
        self.path = path or os.path.join(base, "NovaHud", "budget_data.json")
        self.data = self._load()

    # ---------------- fichier ----------------
    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            data = {}
        if data.get("date") != self._today():
            data = {"date": self._today(),
                    "currency": data.get("currency", "Ar"),
                    "points": [0], "entries": []}
        data.setdefault("points", [0])
        data.setdefault("entries", [])
        data.setdefault("currency", "Ar")
        return data

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, ensure_ascii=False, indent=1)
        except OSError:
            pass

    @staticmethod
    def _today():
        return datetime.date.today().isoformat()

    def _check_day(self):
        if self.data.get("date") != self._today():
            currency = self.data.get("currency", "Ar")
            self.data = {"date": self._today(), "currency": currency,
                         "points": [0], "entries": []}
            self.save()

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
