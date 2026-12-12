# ============================================================
# NOVA HUD - budget_manager.py
# Suivi financier du jour : budget/entrees, depenses, solde,
# historique. Sauvegarde JSON locale :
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
            data = {"date": self._today(), "currency": data.get("currency", "Ar"),
                    "transactions": []}
        data.setdefault("transactions", [])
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
                         "transactions": []}
            self.save()

    # ---------------- actions ----------------
    def set_currency(self, currency):
        self._check_day()
        self.data["currency"] = currency
        self.save()
        self.changed.emit()

    def set_budget(self, amount):
        """Definit le budget initial du jour (remplace tout)."""
        self._check_day()
        self.data["transactions"] = [{"type": "in", "label": "Budget du jour",
                                      "amount": float(amount),
                                      "time": datetime.datetime.now().strftime("%H:%M")}]
        self.save()
        self.changed.emit()

    def reset_day(self):
        """Reinitialise la journee : plus de transactions."""
        self._check_day()
        self.data["transactions"] = []
        self.save()
        self.changed.emit()

    def add_income(self, amount, label="Entree d'argent"):
        """Ajoute une entree : le solde monte."""
        self._check_day()
        self.data["transactions"].append(
            {"type": "in", "label": label, "amount": float(amount),
             "time": datetime.datetime.now().strftime("%H:%M")})
        self.save()
        self.changed.emit()

    def add_expense(self, amount, label="Depense"):
        """Ajoute une depense : le solde descend."""
        self._check_day()
        self.data["transactions"].append(
            {"type": "out", "label": label, "amount": float(amount),
             "time": datetime.datetime.now().strftime("%H:%M")})
        self.save()
        self.changed.emit()

    # ---------------- lectures ----------------
    @property
    def currency(self):
        self._check_day()
        return self.data.get("currency", "Ar")

    def budget(self):
        self._check_day()
        for tr in self.data["transactions"]:
            if tr["type"] == "in" and tr["label"] == "Budget du jour":
                return float(tr["amount"])
        return 0.0

    def transactions(self):
        self._check_day()
        return list(self.data["transactions"])

    def balance(self):
        self._check_day()
        total = 0.0
        for tr in self.data["transactions"]:
            if tr["type"] == "in":
                total += float(tr["amount"])
            else:
                total -= float(tr["amount"])
        return total

    def spent(self):
        self._check_day()
        return sum(float(tr["amount"]) for tr in self.data["transactions"]
                   if tr["type"] == "out")

    def remaining_pct(self):
        budget = self.budget()
        if budget <= 0:
            return 0.0
        return max(0.0, min(100.0, self.balance() / budget * 100.0))

    def summary(self):
        """Phrase de synthese pour l'assistant vocal."""
        cur = self.currency
        return "Solde : {:.0f} {}, depense aujourd'hui : {:.0f} {}".format(
            self.balance(), cur, self.spent(), cur)
