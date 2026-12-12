# ============================================================
# Vayli-HUD - hud_window.py
# La fenetre principale : sans bordure, transparente, toujours
# au premier plan, anquee en haut au centre de l'ecran.
# Double etat : pilule 220x36 <-> tiroir 540x190, animation
# fluide (QPropertyAnimation), survol ou Ctrl+Espace.
# ============================================================
import datetime

from PySide6.QtCore import (
    QEasingCurve, QPropertyAnimation, QRect, QTimer, Qt,
)
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QWidget

from vayli.drawer import Drawer
from vayli.glass import GlassCard
from vayli.pulse import PulseWidget
from vayli.win_tools import GlobalHotkey, apply_blur

COMPACT = (220, 36)
EXPANDED = (540, 190)

QSS = """
#ToolCard {
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 10px;
}
#ToolTitle {
    color: #00F0FF; font-size: 9px; font-weight: 600;
    letter-spacing: 1px;
}
#Muted { color: #aab4cc; font-size: 10px; }
#Timer { color: #b98bff; font-size: 15px; font-weight: 700; }
QLineEdit, QTextEdit {
    background: rgba(255,255,255,0.07); color: #ffffff;
    border: 1px solid rgba(255,255,255,0.14); border-radius: 7px;
    font-size: 10px; padding: 2px 5px;
}
QLineEdit:focus { border-color: #00F0FF; }
#Notes { font-size: 10px; }
QPushButton {
    background: rgba(255,255,255,0.08); color: #e8ecf4;
    border: 1px solid rgba(255,255,255,0.15); border-radius: 7px;
    font-size: 10px; padding: 2px 7px;
}
QPushButton:hover { background: rgba(0,240,255,0.16); border-color: #00F0FF; }
QPushButton:disabled { color: #667089; }
#SmallList {
    background: transparent; border: none; font-size: 10px; color: #dfe4ee;
}
#SmallList::item { padding: 1px 4px; border-radius: 5px; }
#SmallList::item:selected { background: rgba(0,240,255,0.16); }
#SmallList::item:hover { background: rgba(0,240,255,0.12); }
QScrollBar:vertical { width: 0px; }
"""


class HudWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Vayli-HUD")
        self.setWindowFlags(
            Qt.FramelessWindowHint        # aucune bordure Windows
            | Qt.WindowStaysOnTopHint     # toujours au premier plan
            | Qt.Tool                     # pas dans la barre des taches
        )
        self.setAttribute(Qt.WA_TranslucentBackground)   # fond transparent
        self.setStyleSheet(QSS)
        self._activity = None

        # ---------- pilule (etat reduit) ----------
        self.pill = GlassCard(radius=18, parent=self)
        pl = QHBoxLayout(self.pill)
        pl.setContentsMargins(12, 0, 12, 0)
        pl.setSpacing(8)
        self.pulse_mini = PulseWidget(96, 20)
        pl.addWidget(self.pulse_mini)
        self.pill_label = QLabel("")
        self.pill_label.setStyleSheet(
            "color:#e8ecf4; font-size:12px; font-weight:600; background:transparent;")
        pl.addWidget(self.pill_label)
        pl.addStretch(1)
        self.mic_dot = QLabel()
        self.mic_dot.setFixedSize(8, 8)
        self._set_mic_dot(False)
        pl.addWidget(self.mic_dot)
        self.pill.setFixedSize(*COMPACT)

        # ---------- tiroir (etat deploye) ----------
        self.drawer = Drawer(parent=self)
        self.drawer.hide()
        self.drawer.activity.connect(self.set_activity)

        # ---------- etat + animation ----------
        self.expanded = False
        self._anim = QPropertyAnimation(self, b"geometry")
        self._anim.setDuration(260)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.finished.connect(self._on_anim_done)

        self._collapse_timer = QTimer(self)
        self._collapse_timer.setSingleShot(True)
        self._collapse_timer.timeout.connect(self._auto_collapse)

        self.setFixedSize(*COMPACT)
        self._place(COMPACT)

        # raccourci global Ctrl+Espace
        self.hotkey = GlobalHotkey(self, self.toggle)

    # ---------------- positionnement ---------------------------
    def _target_rect(self, size):
        screen = self.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        return QRect(area.x() + (area.width() - size[0]) // 2, area.y(),
                     size[0], size[1])

    def _place(self, size):
        self.setGeometry(self._target_rect(size))

    # ---------------- double etat ------------------------------
    def toggle(self):
        self.expand() if not self.expanded else self.collapse()

    def expand(self):
        if self.expanded:
            return
        self.expanded = True
        self._collapse_timer.stop()
        self.pulse_mini.wake()
        self._set_mic_dot(True)
        self.pill.hide()
        self.drawer.show()
        self._animate(EXPANDED)

    def collapse(self):
        if not self.expanded:
            return
        self.expanded = False
        self._set_mic_dot(False)
        self.drawer.hide()
        self.pill.show()
        self._animate(COMPACT)

    def _animate(self, size):
        self.setMinimumSize(0, 0)
        self.setMaximumSize(16777215, 16777215)
        self._anim.stop()
        self._anim.setStartValue(self.geometry())
        self._anim.setEndValue(self._target_rect(size))
        self._anim.start()

    def _on_anim_done(self):
        size = EXPANDED if self.expanded else COMPACT
        self.setFixedSize(*size)

    # ---------------- evenements souris ------------------------
    def enterEvent(self, event):
        if not self.expanded:
            self.expand()

    def leaveEvent(self, event):
        if self.expanded:
            self._collapse_timer.start(400)

    def _auto_collapse(self):
        if self.expanded and not self.underMouse():
            self.collapse()

    # ---------------- infos dans la pilule ---------------------
    def set_activity(self, text):
        """Affiche une activite (minuteur) a la place de l'horloge."""
        self._activity = text
        self._refresh_pill_label()

    def _refresh_pill_label(self):
        if self._activity:
            self.pill_label.setText(self._activity)
        else:
            self.pill_label.setText(datetime.datetime.now().strftime("%H:%M"))

    def _set_mic_dot(self, on):
        color = "#00F0FF" if on else "#56607a"
        self.mic_dot.setStyleSheet(
            f"background:{color}; border-radius:4px;")

    # ---------------- cycle de vie -----------------------------
    def showEvent(self, event):
        super().showEvent(event)
        apply_blur(self)                      # flou acrylic (Windows)
        if not hasattr(self, "_clock"):
            self._clock = QTimer(self)
            self._clock.timeout.connect(self._refresh_pill_label)
            self._clock.start(5000)
        self._refresh_pill_label()

    def closeEvent(self, event):
        self.hotkey.stop()
        super().closeEvent(event)
