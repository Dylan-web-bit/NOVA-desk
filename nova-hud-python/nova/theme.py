# ============================================================
# NOVA HUD - theme.py
# Palette de la maquette "retro noir & bleu" + QSS global.
# Fond #0A0A0C, cartes #141418, bordures #242429,
# bleu NOVA #38BDF8, emeraude #38E8B0, orange #FF6B2B,
# gris secondaire #8E8E93, texte #F4F4F6.
# ============================================================
from PySide6.QtGui import QColor

BG = QColor("#0A0A0C")         # fond du tiroir
NOTCH_BG = QColor("#05070C")   # fond de l'encoche fermee
CARD = QColor("#141418")       # cartes
BORDER = QColor("#242429")     # bordures
TEXT = QColor("#F4F4F6")       # texte principal
MUTED = QColor("#8E8E93")      # texte secondaire / icones inactives
BLUE = QColor("#38BDF8")       # bleu NOVA (yeux, liens, lecteur)
ACCENT = QColor("#38E8B0")     # emeraude (budget +, etats actifs)
ORANGE = QColor("#FF6B2B")     # temperature, depenses, fermer
RED = QColor("#FF453A")

QSS = """
* { color: #F4F4F6; font-family: 'Segoe UI', 'Inter', sans-serif; font-size: 12px; }
#HeaderTitle { font-size: 13px; font-weight: 600; }
#HeaderSub { color: #A1A1AA; font-size: 12px; font-weight: 500; }
#Muted { color: #8E8E93; font-size: 11px; }
#Tiny { color: #6B6B76; font-size: 10px; }
#Mono, #MonoClock, #MonoVal, #MonoBig {
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
#MonoClock { font-size: 28px; font-weight: 700; letter-spacing: -0.5px; }
#MonoVal { font-size: 12px; font-weight: 600; }
#MonoBig { font-size: 15px; font-weight: 700; }
#CardLabel { color: #8E8E93; font-size: 11px; font-weight: 500;
    letter-spacing: 1px; }
#Card {
    background: #141418;
    border: 1px solid #242429;
    border-radius: 18px;
}
#Card16 {
    background: #141418;
    border: 1px solid #242429;
    border-radius: 16px;
}
#BadgeGreen {
    background: rgba(56,232,176,26); color: #38E8B0;
    border: 1px solid rgba(56,232,176,64); border-radius: 9px;
    font-size: 10px; padding: 1px 8px; font-weight: 600;
}
#BadgeBlue {
    background: rgba(56,189,248,38); color: #38BDF8; border: none;
    border-radius: 9px; font-size: 10px; padding: 1px 8px;
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
#BadgeOrange {
    background: rgba(255,107,43,38); color: #FF6B2B; border: none;
    border-radius: 9px; font-size: 10px; padding: 1px 8px;
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
#BadgeGray {
    background: #242429; color: #A1A1AA; border: none;
    border-radius: 9px; font-size: 10px; padding: 1px 8px;
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
#BatteryPill {
    background: #141418; border: 1px solid #242429; border-radius: 10px;
}
#BatteryGreen { color: #38E8B0; font-weight: 600; font-size: 11px;
    font-family: 'JetBrains Mono', 'Consolas', monospace; }
#BatteryOrange { color: #FF6B2B; font-weight: 600; font-size: 11px;
    font-family: 'JetBrains Mono', 'Consolas', monospace; }
QLineEdit, QComboBox {
    background: #0D0D10; color: #F4F4F6;
    border: 1px solid #262630; border-radius: 10px;
    font-size: 11px; padding: 4px 8px;
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
QLineEdit:focus { border-color: #38E8B0; }
QLineEdit[expenseFocus="true"]:focus { border-color: #FF6B2B; }
QComboBox { font-size: 11px; padding: 2px 6px; }
QComboBox QAbstractItemView {
    background: #141418; border: 1px solid #242429;
    selection-background-color: #242429;
}
QPushButton {
    background: #1C1C22; color: #F4F4F6;
    border: 1px solid #2C2C35; border-radius: 10px;
    font-size: 11px; padding: 4px 10px;
}
QPushButton:hover { background: #25252E; }
QPushButton:disabled { color: #55555c; }
QPushButton#GreenBtn {
    background: #38E8B0; color: #08110E; font-weight: 700; border: none;
}
QPushButton#GreenBtn:hover { background: #4DF5C0; }
QPushButton#BlueBtn {
    background: #38BDF8; color: #050A10; font-weight: 700; border: none;
}
QPushButton#BlueBtn:hover { background: #56C7FA; }
QPushButton#GameBtn {
    background: #1C1C22; color: #38E8B0; border: 1px solid #2C2C35;
    font-size: 11px; font-weight: 500; padding: 3px 10px; border-radius: 8px;
}
QPushButton#GameBtn:hover { border-color: rgba(56,232,176,153); }
QPushButton#GameBtn:checked { color: #38E8B0; }
QPushButton#GameBtn:!checked { color: #8E8E93; }
QPushButton#LinkBtn {
    background: transparent; color: #8E8E93; border: none; font-size: 10px;
    padding: 0;
}
QPushButton#LinkBtn:hover { color: #FF6B2B; }
QPushButton#CityBtn {
    background: #1C1C22; color: #8E8E93; border: 1px solid #2C2C35;
    border-radius: 8px; font-size: 11px; padding: 2px 8px;
}
QPushButton#CityBtn:hover { background: #25252E; }
QPushButton#CityBtn:checked { color: #F4F4F6; }
QPushButton#SourceBtn {
    background: #1D1D24; color: #A1A1AA; border: 1px solid #2C2C36;
    border-radius: 8px; font-size: 11px; padding: 3px 10px;
}
QPushButton#SourceBtn:hover { background: #262630; }
QPushButton#SourceBtn:checked {
    color: #38BDF8; border-color: rgba(56,189,248,128); font-weight: 600;
}
QPushButton#ShelfAdd {
    background: #1E1E25; color: #38E8B0; border: 1px solid #32323D;
    border-radius: 10px; font-size: 11px; font-weight: 600;
}
QPushButton#ShelfAdd:hover { background: #282832; }
QPushButton#SpeakBtn {
    background: rgba(56,189,248,38); color: #38BDF8;
    border: 1px solid rgba(56,189,248,102); border-radius: 10px;
    font-size: 11px; font-weight: 600; padding: 3px 12px;
}
QPushButton#SpeakBtn:hover { background: rgba(56,189,248,64); }
QPushButton#SpeakBtn:checked { color: #38E8B0;
    border-color: rgba(56,232,176,102); background: rgba(56,232,176,38); }
QProgressBar {
    background: #222229; border: none; border-radius: 4px;
}
QProgressBar::chunk { background: #38E8B0; border-radius: 4px; }
QListWidget {
    background: transparent; border: none; font-size: 11px;
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
QListWidget::item { padding: 2px 4px; border-radius: 6px; }
QListWidget::item:selected { background: #0D0D10; color: #F4F4F6; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical {
    background: transparent; width: 5px; margin: 0;
}
QScrollBar::handle:vertical {
    background: #282830; border-radius: 2px; min-height: 20px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 5px; }
QScrollBar::handle:horizontal { background: #282830; border-radius: 2px; }
QSlider::groove:horizontal {
    height: 4px; background: #23232B; border-radius: 2px;
}
QSlider::sub-page:horizontal { background: #38BDF8; border-radius: 2px; }
QSlider::handle:horizontal {
    width: 10px; height: 10px; margin: -3px 0; border-radius: 5px;
    background: #38BDF8;
}
QMenu {
    background: #141418; border: 1px solid #242429; border-radius: 10px;
    padding: 4px;
}
QMenu::item { padding: 5px 18px; border-radius: 6px; }
QMenu::item:selected { background: #242429; }
"""
