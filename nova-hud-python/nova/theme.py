# ============================================================
# NOVA HUD - theme.py
# Palette OLED + QSS global.
# Fond noir profond #0A0A0C, cartes gris carbone #141418,
# bordures subtiles #242429, accent neon cyan/emeraude #38E8B0,
# orange #FF6B2B pour les etats actifs, gris #8E8E93 inactif.
# ============================================================
from PySide6.QtGui import QColor

BG = QColor("#0A0A0C")        # fond noir profond OLED
CARD = QColor("#141418")      # cartes gris carbone
BORDER = QColor("#242429")    # bordures subtiles
TEXT = QColor("#FFFFFF")      # texte blanc
MUTED = QColor("#8E8E93")     # icones/texte inactifs (gris clair)
ACCENT = QColor("#38E8B0")    # neon cyan / emeraude
ORANGE = QColor("#FF6B2B")    # interrupteurs actifs / alertes
RED = QColor("#FF453A")       # baisse du solde budget

QSS = """
* { color: #FFFFFF; font-family: 'Segoe UI', sans-serif; }
#HeaderTitle { font-size: 14px; font-weight: 700; }
#Muted { color: #8E8E93; font-size: 11px; }
#BigClock { font-size: 34px; font-weight: 700; }
#Card {
    background: #141418;
    border: 1px solid #242429;
    border-radius: 16px;
}
#ToolTitle {
    color: #38E8B0; font-size: 10px; font-weight: 600;
    letter-spacing: 1px;
}
#BatteryGreen { color: #38E8B0; font-weight: 700; font-size: 12px; }
#BatteryOrange { color: #FF6B2B; font-weight: 700; font-size: 12px; }
QLineEdit, QTextEdit, QDoubleSpinBox {
    background: #141418; color: #FFFFFF;
    border: 1px solid #242429; border-radius: 8px;
    font-size: 11px; padding: 3px 6px;
}
QLineEdit:focus, QTextEdit:focus, QDoubleSpinBox:focus { border-color: #38E8B0; }
QPushButton {
    background: #141418; color: #FFFFFF;
    border: 1px solid #242429; border-radius: 8px;
    font-size: 11px; padding: 4px 10px;
}
QPushButton:hover { border-color: #38E8B0; }
QPushButton:disabled { color: #55555c; }
QPushButton#Accent {
    background: #38E8B0; color: #0A0A0C; font-weight: 700; border: none;
}
QPushButton#Accent:hover { background: #5df0c4; }
QPushButton#Orange {
    background: #FF6B2B; color: #0A0A0C; font-weight: 700; border: none;
}
QPushButton#Pin:checked, QPushButton#Toggle:checked {
    background: #FF6B2B; color: #0A0A0C; font-weight: 700; border: none;
}
QPushButton#PlayBtn {
    background: #FFFFFF; color: #0A0A0C; font-size: 18px;
    border: 2px solid #FFFFFF; border-radius: 24px; font-weight: 700;
}
QPushButton#PlayBtn:hover { background: #e8fff8; }
QProgressBar {
    background: #141418; border: 1px solid #242429;
    border-radius: 6px; height: 10px; text-align: center;
    color: #8E8E93; font-size: 8px;
}
QProgressBar::chunk { background: #38E8B0; border-radius: 5px; }
QListWidget {
    background: #141418; border: 1px solid #242429;
    border-radius: 12px; font-size: 11px;
}
QListWidget::item { padding: 3px 6px; }
QListWidget::item:selected { background: #242429; }

/* Dock : pilule sombre, icone active = cercle blanc plein a icone noire */
#DockPill {
    background: #141418;
    border: 1px solid #242429;
    border-radius: 24px;
}
QPushButton#DockBtn {
    background: transparent; color: #8E8E93;
    border: 1px solid #242429; border-radius: 19px;
    font-size: 16px; padding: 0;
}
QPushButton#DockBtn:hover { border-color: #8E8E93; }
QPushButton#DockBtn:checked {
    background: #FFFFFF; color: #0A0A0C;
    border: 2px solid #FFFFFF; font-weight: 700;
}
QScrollBar:vertical { width: 0px; }
"""
