# ============================================================
# NOVA HUD - rappel_tab.py
# Onglet "Rappel" du tiroir : tu ecris un mot, une phrase ou un
# TABLEAU (colle-le depuis Excel : colonnes separees par
# tabulation, "|" ou ";"), tu choisis quand l'afficher, et NOVA le
# garde pour toujours (rappels.json) et l'affiche dans une petite
# bulle en haut au centre de l'ecran.
# ============================================================
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem,
                               QPlainTextEdit, QPushButton, QVBoxLayout,
                               QWidget)

from nova.rappel_manager import (LIBELLES, MODES, MODES_AVEC_HEURE,
                                 extrait, libelle_prochain)

_STYLE_CARTE = ("QFrame#RappelCard { background:#141418;"
                " border:1px solid #242429; border-radius:13px; }")
_STYLE_TEXTE = (
    "QPlainTextEdit { background:#0A0A0C; color:#F4F4F6;"
    " border:1px solid rgba(255,255,255,26); border-radius:8px;"
    " font-size:11px; padding:3px 6px; }"
    "QPlainTextEdit:focus { border-color:#38BDF8; }")
_STYLE_LISTE = (
    "QListWidget { background:transparent; border:none; outline:0;"
    " font-size:11px; }"
    "QListWidget::item { padding:3px 4px; border-radius:6px; }"
    "QListWidget::item:selected { background:rgba(56,189,248,38);"
    " color:#FFFFFF; }"
    "QListWidget::item:hover { background:rgba(255,255,255,15); }")
_STYLE_COMBO = (
    "QComboBox { background:#0A0A0C; color:#F4F4F6;"
    " border:1px solid rgba(255,255,255,26); border-radius:8px;"
    " font-size:11px; padding:2px 8px; }"
    "QComboBox QAbstractItemView { background:#141418; color:#F4F4F6;"
    " selection-background-color:#242429; border:1px solid #242429; }")

_PREFIXE = {"note": "·", "une_fois": "", "chaque_jour": "↻",
            "demarrage": "⚑"}


def _carte(nom="RappelCard"):
    f = QFrame()
    f.setObjectName(nom)
    f.setStyleSheet(_STYLE_CARTE)
    return f


class RappelTab(QWidget):
    afficher = Signal(dict)     # demande d'afficher la bulle (apercu)

    def __init__(self, manager, parent=None):
        super().__init__(parent)
        self._m = manager
        self._courant = None            # id du rappel en edition

        racine = QHBoxLayout(self)
        racine.setContentsMargins(0, 0, 0, 0)
        racine.setSpacing(8)

        # ---------- liste (gauche) ----------
        gauche = _carte()
        gauche.setFixedWidth(196)
        gl = QVBoxLayout(gauche)
        gl.setContentsMargins(10, 8, 6, 8)
        gl.setSpacing(4)
        t = QLabel("MES RAPPELS")
        t.setObjectName("CardLabel")
        gl.addWidget(t)
        self.liste = QListWidget()
        self.liste.setStyleSheet(_STYLE_LISTE)
        self.liste.setUniformItemSizes(True)
        gl.addWidget(self.liste, 1)
        racine.addWidget(gauche)

        # ---------- editeur (droite) ----------
        droite = _carte()
        dl = QVBoxLayout(droite)
        dl.setContentsMargins(10, 8, 10, 8)
        dl.setSpacing(5)
        t2 = QLabel("MOT, PHRASE OU TABLEAU")
        t2.setObjectName("CardLabel")
        dl.addWidget(t2)

        self.texte = QPlainTextEdit()
        self.texte.setStyleSheet(_STYLE_TEXTE)
        self.texte.setPlaceholderText(
            "Écris ici, ou colle un tableau (colonnes séparées par "
            "tabulation, | ou ;)")
        self.texte.setTabChangesFocus(False)
        dl.addWidget(self.texte, 1)

        ligne = QHBoxLayout()
        ligne.setSpacing(6)
        self.mode = QComboBox()
        self.mode.setStyleSheet(_STYLE_COMBO)
        for m in MODES:
            self.mode.addItem(LIBELLES[m], m)
        ligne.addWidget(self.mode, 1)
        self.heure = QLineEdit()
        self.heure.setPlaceholderText("HH:MM")
        self.heure.setFixedWidth(58)
        self.heure.setMaxLength(5)
        ligne.addWidget(self.heure)
        dl.addLayout(ligne)

        boutons = QHBoxLayout()
        boutons.setSpacing(6)
        self.btn_save = QPushButton("Enregistrer")
        self.btn_save.setObjectName("PlayBtn")
        self.btn_voir = QPushButton("Afficher la bulle")
        self.btn_voir.setObjectName("RoundBtn")
        self.btn_new = QPushButton("Nouveau")
        self.btn_new.setObjectName("LinkBtn")
        self.btn_del = QPushButton("Supprimer")
        self.btn_del.setObjectName("LinkBtn")
        for b in (self.btn_save, self.btn_voir, self.btn_new, self.btn_del):
            b.setCursor(Qt.PointingHandCursor)
        boutons.addWidget(self.btn_save)
        boutons.addWidget(self.btn_voir)
        boutons.addStretch(1)
        boutons.addWidget(self.btn_new)
        boutons.addWidget(self.btn_del)
        dl.addLayout(boutons)

        self.etat = QLabel("")
        self.etat.setObjectName("Tiny")
        dl.addWidget(self.etat)
        racine.addWidget(droite, 1)

        # ---------- liens ----------
        self.btn_save.clicked.connect(self._enregistrer)
        self.btn_voir.clicked.connect(self._apercu)
        self.btn_new.clicked.connect(self._nouveau)
        self.btn_del.clicked.connect(self._supprimer)
        self.mode.currentIndexChanged.connect(self._maj_heure)
        self.heure.textEdited.connect(self._heure_saisie)
        self.liste.currentItemChanged.connect(self._selection)
        self.liste.itemChanged.connect(self._coche)
        # Rafraichissement differe : on ne vide jamais la liste pendant
        # qu'un de ses signaux (case cochee) est encore en cours.
        self._m.changed.connect(
            lambda: QTimer.singleShot(0, self._rafraichir))

        self._maj_heure()
        self._rafraichir()

    # ---------------- liste ----------------
    def _rafraichir(self):
        courant = self._courant
        self.liste.blockSignals(True)
        self.liste.clear()
        for r in self._m.liste():
            pref = r["heure"] if r["heure"] else ""
            pref = (pref + " " + _PREFIXE.get(r["mode"], "")).strip()
            libelle = (pref + "  " if pref else "") + extrait(r["texte"], 20)
            it = QListWidgetItem(libelle)
            it.setData(Qt.UserRole, r["id"])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if r["actif"] else Qt.Unchecked)
            suite = libelle_prochain(r)
            it.setToolTip(r["texte"] + ("\n\nProchain : " + suite
                                        if suite else ""))
            self.liste.addItem(it)
            if r["id"] == courant:
                self.liste.setCurrentItem(it)
        self.liste.blockSignals(False)

    def _selection(self, item, _prev=None):
        if item is None:
            return
        rid = item.data(Qt.UserRole)
        r = self._m.get(rid)
        if r is None:
            return
        self._courant = rid
        self.texte.setPlainText(r["texte"])
        self.mode.setCurrentIndex(max(0, MODES.index(r["mode"])))
        self.heure.setText(r["heure"])
        suite = libelle_prochain(r)
        self.etat.setText("Prochain : " + suite if suite else "")

    def _coche(self, item):
        rid = item.data(Qt.UserRole)
        self._m.basculer(rid, item.checkState() == Qt.Checked)

    # ---------------- actions ----------------
    def _maj_heure(self):
        avec = self.mode.currentData() in MODES_AVEC_HEURE
        self.heure.setEnabled(True)  # toujours cliquable
        if not avec:
            self.heure.clear()

    def _heure_saisie(self, texte):
        # taper une heure en mode Note/Demarrage -> passe tout seul en "Une fois"
        if texte.strip() and self.mode.currentData() not in MODES_AVEC_HEURE:
            i = self.mode.findData("une_fois")
            self.mode.blockSignals(True)
            self.mode.setCurrentIndex(i)
            self.mode.blockSignals(False)

    def _charge_courante(self):
        return {"id": self._courant or "",
                "texte": self.texte.toPlainText().strip("\n\r "),
                "mode": self.mode.currentData(),
                "heure": self.heure.text().strip(),
                "retard_min": 0}

    def _enregistrer(self):
        c = self._charge_courante()
        ok, msg, item = self._m.enregistrer(
            self._courant, c["texte"], c["mode"], c["heure"])
        if ok and item:
            self._courant = item["id"]
            self._rafraichir()
            suite = libelle_prochain(item)
            msg = "Enregistré ✓" + (" · prochain : " + suite if suite else "")
            self.etat.setStyleSheet("color:#38E8B0; font-size:10px;")
        else:
            self.etat.setStyleSheet("color:#FF6B2B; font-size:10px;")
        self.etat.setText(msg)

    def _apercu(self):
        c = self._charge_courante()
        if not c["texte"]:
            self.etat.setStyleSheet("color:#FF6B2B; font-size:10px;")
            self.etat.setText("Écris d'abord quelque chose à afficher.")
            return
        self.afficher.emit(c)

    def _nouveau(self):
        self._courant = None
        self.liste.blockSignals(True)
        self.liste.clearSelection()
        self.liste.setCurrentItem(None)
        self.liste.blockSignals(False)
        self.texte.clear()
        self.mode.setCurrentIndex(0)
        self.heure.clear()
        self.etat.setText("")
        self.texte.setFocus()

    def _supprimer(self):
        if self._courant and self._m.supprimer(self._courant):
            self._nouveau()
            self.etat.setStyleSheet("color:#8E8E93; font-size:10px;")
            self.etat.setText("Supprimé.")
