# ============================================================
# NOVA - tabs/budget_tab.py
# Suivi budget du jour : budget saisi, depenses ajoutees,
# solde calcule, graphique en barres de l'evolution.
# Persiste dans %LOCALAPPDATA%/NOVA/storage.json.
# ============================================================
import datetime

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton,
    QDoubleSpinBox, QVBoxLayout, QWidget,
)

from nova_app.theme import ACCENT, ORANGE
from nova_app.storage import Storage
from nova_app.widgets import Card


class BudgetChart(QWidget):
    """Barres du solde restant apres chaque depense du jour."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(70)
        self._points = []   # [(label, solde, budget)]

    def set_points(self, points):
        self._points = points
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        if not self._points:
            p.setPen(QColor("#9aa0aa"))
            p.drawText(self.rect(), Qt.AlignCenter,
                       "Ajoute des depenses pour voir la courbe")
            p.end()
            return
        budget = self._points[0][2] or 1
        top = max(budget, max(b for _, b, _ in self._points)) * 1.1
        n = len(self._points)
        bw = w / max(1, n + 1)
        for i, (_, solde, _) in enumerate(self._points):
            bh = abs(solde) / top * (h - 10)
            x = (i + 0.5) * bw
            color = QColor(ACCENT) if solde >= 0 else QColor(ORANGE)
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(x, h - bh, bw * 0.6, bh), 3, 3)
        # ligne du budget initial
        y0 = h - (budget / top) * (h - 10)
        p.setPen(QColor("#44444a"))
        p.drawLine(0, int(y0), w, int(y0))
        p.end()


class BudgetTab(Card):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.storage = Storage()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.budget_spin = QDoubleSpinBox()
        self.budget_spin.setRange(0, 100000)
        self.budget_spin.setDecimals(2)
        self.budget_spin.setPrefix("Budget du jour : ")
        self.budget_spin.setSuffix(" EUR")
        self.budget_set = QPushButton("Definir")
        self.budget_set.setObjectName("Accent")
        self.budget_set.clicked.connect(self._set_budget)
        row.addWidget(self.budget_spin, 1)
        row.addWidget(self.budget_set)
        lay.addLayout(row)

        row2 = QHBoxLayout()
        row2.setSpacing(6)
        self.expense_label = QLineEdit()
        self.expense_label.setPlaceholderText("Depense (ex : kebab)")
        self.expense_amount = QDoubleSpinBox()
        self.expense_amount.setRange(0, 100000)
        self.expense_amount.setDecimals(2)
        self.expense_amount.setPrefix("-")
        self.expense_amount.setSuffix(" EUR")
        self.expense_add = QPushButton("Ajouter")
        self.expense_add.clicked.connect(self._add_expense)
        row2.addWidget(self.expense_label, 1)
        row2.addWidget(self.expense_amount)
        row2.addWidget(self.expense_add)
        lay.addLayout(row2)

        mid = QHBoxLayout()
        self.expense_list = QListWidget()
        self.expense_list.setFixedHeight(84)
        mid.addWidget(self.expense_list, 1)
        self.chart = BudgetChart()
        mid.addWidget(self.chart, 1)
        lay.addLayout(mid, 1)

        self.balance = QLabel("Solde : --")
        self.balance.setStyleSheet("font-size:15px; font-weight:700;")
        lay.addWidget(self.balance)

        self._load_day()

    # ---------- stockage ----------
    def _today(self):
        return datetime.date.today().isoformat()

    def _load_day(self):
        if self.storage.get("budget_date") != self._today():
            self.storage.set("budget_date", self._today())
            self.storage.set("budget_amount", 0.0)
            self.storage.set("expenses", [])
        self.budget_spin.setValue(float(self.storage.get("budget_amount", 0)))
        self._refresh()

    def _set_budget(self):
        self.storage.set("budget_amount", float(self.budget_spin.value()))
        self._refresh()

    def _add_expense(self):
        label = self.expense_label.text().strip() or "Depense"
        amount = float(self.expense_amount.value())
        if amount <= 0:
            return
        expenses = self.storage.get("expenses", [])
        expenses.append({"label": label, "amount": amount})
        self.storage.set("expenses", expenses)
        self.expense_label.clear()
        self.expense_amount.setValue(0)
        self._refresh()

    def _refresh(self):
        budget = float(self.storage.get("budget_amount", 0))
        expenses = self.storage.get("expenses", [])
        self.expense_list.clear()
        points = [(("Depart", budget, budget))]
        solde = budget
        for exp in expenses:
            solde -= float(exp["amount"])
            self.expense_list.addItem(
                "{}  -  {:.2f} EUR".format(exp["label"], float(exp["amount"])))
            points.append((exp["label"], solde, budget))
        self.chart.set_points(points)
        state = "OK" if solde >= 0 else "DEPASSE !"
        self.balance.setText("Solde restant : {:.2f} EUR ({})".format(solde, state))
        self.balance.setStyleSheet(
            "font-size:15px; font-weight:700; color:{};".format(
                "#00F5D4" if solde >= 0 else "#FF6B2B"))
