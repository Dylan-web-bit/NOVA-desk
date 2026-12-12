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
#MonoClock { font-family: 'Consolas', 'JetBrains Mono', monospace;
    font-size: 26px; font-weight: 700; }
#MonoVal, #MonoMuted { font-family: 'Consolas', 'JetBrains Mono', monospace;
    font-size: 11px; }
#MonoMuted { color: #8E8E93; }
#MonoBig { font-size: 19px; font-weight: 700; }
#AccentSmall { color: #38E8B0; font-size: 11px; font-weight: 600; }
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
QPushButton#SoftBtn {
    background: #1E1E26; color: #FFFFFF; border: 1px solid rgba(255,255,255,26);
}
QPushButton#SoftBtn:hover { background: #282832; }
QPushButton#LinkBtn {
    background: transparent; color: #8E8E93; border: none; font-size: 10px;
}
QPushButton#LinkBtn:hover { color: #FF6B2B; }
QPushButton#Chip {
    background: rgba(255,255,255,15); color: rgba(255,255,255,204);
    border: none; font-size: 11px; padding: 3px 10px; border-radius: 8px;
}
QPushButton#Chip:hover { background: rgba(255,255,255,26); }
QPushButton#MicPill {
    background: #38E8B0; color: #0A0A0C; font-weight: 700;
    border: none; border-radius: 12px; padding: 3px 12px; font-size: 11px;
}
QPushButton#MicPill:checked { background: #FF6B2B; color: #FFFFFF; }
QPushButton#IconBtn {
    background: transparent; color: #8E8E93; border: none; font-size: 12px;
}
QPushButton#IconBtn:hover { background: rgba(255,255,255,26); color: #FFFFFF; }
QPushButton#IconBtn:checked { color: #FF6B2B; }
QPushButton#SegBtn {
    background: transparent; color: #8E8E93; border: 1px solid transparent;
    font-size: 10px; padding: 1px 8px; border-radius: 6px;
}
QPushButton#SegBtn:checked {
    border: 1px solid #FF6B2B; color: #FFFFFF; font-weight: 600;
}
QPushButton#Pin:checked, QPushButton#Toggle:checked {
    background: #FF6B2B; color: #0A0A0C; font-weight: 700; border: none;
}
QPushButton#PlayBtn {
    background: #FFFFFF; color: #0A0A0C; font-size: 17px;
    border: none; border-radius: 22px; font-weight: 700;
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
    background: #121216;
    border: 1px solid #222228;
    border-radius: 22px;
}
QPushButton#DockBtn {
    background: transparent; color: #8E8E93;
    border: none; border-radius: 17px;
    font-size: 14px; padding: 0;
}
QPushButton#DockBtn:hover {
    color: #FFFFFF; background: rgba(255,255,255,20);
}
QPushButton#DockBtn:checked {
    background: #FFFFFF; color: #0A0A0C;
    font-weight: 700;
}
QScrollBar:vertical { width: 0px; }
"""
