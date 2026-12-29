# ============================================================
# NOVA HUD - toast.py
# Petite bulle de notification des rappels : centree en haut de
# l'ecran (sous l'encoche NOVA), compacte (largeur 220-420 px),
# style NOVA (fond #0A0A0C, lueur bleue). Elle ne prend jamais le
# focus (pas d'interruption en jeu ni en frappe). Se ferme toute
# seule (7 a 25 s selon la longueur ; survol = pause), au clic, ou
# avec "OK". "+10 min" la re-affiche plus tard.
# Plusieurs rappels a la suite : ils s'affichent l'un apres l'autre.
# ============================================================
import html

from PySide6.QtCore import (QEasingCurve, QParallelAnimationGroup, QPoint,
                            QPropertyAnimation, QRectF, Qt, QTimer, Signal)
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel,
                               QPushButton, QVBoxLayout, QWidget)

from nova.rappel_manager import REPORT_MIN, detecter_tableau

LARGEUR_MIN = 220
LARGEUR_MAX = 420
MAX_LIGNES = 6          # lignes affichees (le reste : "... +N")
MAX_LIGNES_TABLEAU = 7
MARGE_OMBRE = 6         # place pour la lueur autour de la bulle


def _html_corps(texte):
    """HTML compact du texte, ou du tableau s'il y en a un.
    Retourne (html, largeur_estimee_px)."""
    tab = detecter_tableau(texte)
    if tab:
        reste = max(0, len(tab) - MAX_LIGNES_TABLEAU)
        lignes = tab[:MAX_LIGNES_TABLEAU]
        rows = []
        for i, row in enumerate(lignes):
            cells = []
            for c in row:
                style = ("padding:2px 8px 2px 0; color:#38BDF8;"
                         " font-weight:600;" if i == 0
                         else "padding:2px 8px 2px 0;")
                cells.append('<td style="{}">{}</td>'.format(
                    style, html.escape(c)))
            rows.append("<tr>" + "".join(cells) + "</tr>")
        corps = '<table cellspacing="0" cellpadding="0">{}</table>'.format(
            "".join(rows))
        if reste:
            corps += '<div style="color:#8E8E93;">… +{} ligne(s)</div>'.format(
                reste)
        return corps, len(tab[0]) * 92 + 52
    lignes = [ln.rstrip() for ln in texte.splitlines()]
    while lignes and not lignes[-1].strip():
        lignes.pop()
    reste = max(0, len(lignes) - MAX_LIGNES)
    affichees = lignes[:MAX_LIGNES]
    corps = "<br>".join(html.escape(ln) for ln in affichees)
    if reste:
        corps += '<br><span style="color:#8E8E93;">… +{} ligne(s)</span>'.format(
            reste)
    fm = QFontMetrics(QApplication.font())
    plus_long = max((fm.horizontalAdvance(ln) for ln in affichees),
                    default=100)
    return corps, plus_long + 56


class RappelToast(QWidget):
    reporter = Signal(str)      # id du rappel : "+10 min"
    ferme = Signal(str)         # id du rappel : bulle fermee

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint
                            | Qt.WindowStaysOnTopHint
                            | Qt.Tool
                            | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)

        self._file = []         # (charge, y_ancre, ecran) en attente
        self._courant = None
        self._y = 18
        self._ecran = None
        self._ferme_en_cours = False

        lay = QVBoxLayout(self)
        m = MARGE_OMBRE + 11
        lay.setContentsMargins(m, MARGE_OMBRE + 8, m, MARGE_OMBRE + 7)
        lay.setSpacing(4)

        self.entete = QLabel()
        self.entete.setStyleSheet(
            "color:#38BDF8; font-size:9px; font-weight:700;"
            " letter-spacing:1px; background:transparent;")
        lay.addWidget(self.entete)

        self.corps = QLabel()
        self.corps.setTextFormat(Qt.RichText)
        self.corps.setWordWrap(True)
        self.corps.setStyleSheet(
            "color:#F4F4F6; font-size:12px; background:transparent;")
        lay.addWidget(self.corps)

        pied = QHBoxLayout()
        pied.setSpacing(10)
        pied.addStretch(1)
        self.btn_report = QPushButton("+{} min".format(REPORT_MIN))
        self.btn_ok = QPushButton("OK")
        for b, couleur in ((self.btn_report, "#8E8E93"),
                           (self.btn_ok, "#38E8B0")):
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.setStyleSheet(
                "QPushButton {{ background:transparent; border:none;"
                " color:{}; font-size:10px; font-weight:600; padding:0;}}"
                "QPushButton:hover {{ color:#FFFFFF; }}".format(couleur))
            pied.addWidget(b)
        lay.addLayout(pied)
        self.btn_ok.clicked.connect(self.fermer)
        self.btn_report.clicked.connect(self._on_report)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.fermer)

        self._anim = QParallelAnimationGroup(self)
        self._a_op = QPropertyAnimation(self, b"windowOpacity")
        self._a_pos = QPropertyAnimation(self, b"pos")
        self._a_pos.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.addAnimation(self._a_op)
        self._anim.addAnimation(self._a_pos)
        self._anim.finished.connect(self._fin_animation)

    # ---------------- API ----------------
    def afficher(self, charge, y_ancre=18, ecran=None):
        """Met un rappel en file ; l'affiche tout de suite si libre."""
        self._file.append((charge, y_ancre, ecran))
        if self._courant is None:
            self._suivant()

    def texte_affiche(self):
        return self.corps.text()

    # ---------------- affichage ----------------
    def _suivant(self):
        if not self._file:
            self._courant = None
            return
        charge, y, ecran = self._file.pop(0)
        self._courant = charge
        self._y = y
        self._ecran = ecran
        self._ferme_en_cours = False

        texte = charge.get("texte", "")
        titre = "RAPPEL"
        if charge.get("heure"):
            titre += " · " + charge["heure"]
        if charge.get("retard_min", 0) > 2 and charge.get("heure"):
            titre = "RAPPEL MANQUÉ · " + charge["heure"]
        self.entete.setText(titre)
        corps, largeur = _html_corps(texte)
        self.corps.setText(corps)
        largeur = max(LARGEUR_MIN, min(LARGEUR_MAX, largeur))
        self.setFixedWidth(largeur + 2 * MARGE_OMBRE)
        self.corps.setFixedWidth(largeur - 22)
        self.corps.adjustSize()
        self.adjustSize()
        self.setFixedHeight(self.sizeHint().height())

        self._larg = largeur + 2 * MARGE_OMBRE
        self._haut = self.height()
        self._placer()
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        # Windows peut ignorer la position posee avant show() : on la
        # reapplique juste apres l'affichage (centre en haut, sans glissade)
        self._placer()
        QTimer.singleShot(0, self._placer)
        QTimer.singleShot(60, self._placer)
        self._anim.stop()
        self._a_op.setDuration(180)
        self._a_op.setStartValue(0.0)
        self._a_op.setEndValue(1.0)
        px, py = self._position()
        self._a_pos.setDuration(1)
        self._a_pos.setStartValue(QPoint(px, py))
        self._a_pos.setEndValue(QPoint(px, py))
        self._anim.start()
        duree = max(7000, min(25000, 6000 + 45 * len(texte)))
        self._timer.start(duree)

    def _position(self):
        ecran = self._ecran or QApplication.primaryScreen()
        zone = ecran.availableGeometry()
        larg = getattr(self, "_larg", None) or self.width()
        x = zone.x() + (zone.width() - larg) // 2
        return x, zone.y() + self._y - MARGE_OMBRE

    def _placer(self):
        if self._courant is None:
            return
        x, y = self._position()
        self.setGeometry(x, y, self._larg, self._haut)

    # ---------------- fermeture ----------------
    def fermer(self):
        if self._courant is None or self._ferme_en_cours:
            return
        self._ferme_en_cours = True
        self._timer.stop()
        self._anim.stop()
        self._a_op.setDuration(150)
        self._a_op.setStartValue(self.windowOpacity())
        self._a_op.setEndValue(0.0)
        px, py = self._position()
        self._a_pos.setDuration(150)
        self._a_pos.setStartValue(QPoint(px, py))
        self._a_pos.setEndValue(QPoint(px, py))
        self._anim.start()

    def _fin_animation(self):
        if not self._ferme_en_cours:
            return
        rid = (self._courant or {}).get("id", "")
        self.hide()
        self._courant = None
        self._ferme_en_cours = False
        self.ferme.emit(rid)
        if self._file:
            QTimer.singleShot(350, self._suivant)

    def _on_report(self):
        rid = (self._courant or {}).get("id", "")
        if rid:
            self.reporter.emit(rid)
        self.fermer()

    # ---------------- souris ----------------
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.fermer()

    def enterEvent(self, event):
        if not self._ferme_en_cours:
            self._timer.stop()          # survol : la bulle reste

    def leaveEvent(self, event):
        if self._courant is not None and not self._ferme_en_cours:
            self._timer.start(2500)

    # ---------------- peinture ----------------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(MARGE_OMBRE, MARGE_OMBRE,
                                         -MARGE_OMBRE, -MARGE_OMBRE)
        # lueur bleue douce autour de la bulle
        for k, alpha in ((5, 10), (3, 20), (1.5, 38)):
            path = QPainterPath()
            path.addRoundedRect(r.adjusted(-k, -k, k, k), 14 + k, 14 + k)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(56, 189, 248, alpha))
            p.drawPath(path)
        path = QPainterPath()
        path.addRoundedRect(r, 14, 14)
        p.setBrush(QColor("#0A0A0C"))
        p.setPen(QPen(QColor(56, 189, 248, 140), 1))
        p.drawPath(path)
        p.end()
