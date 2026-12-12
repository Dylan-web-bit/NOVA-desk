# ============================================================
# NOVA HUD - theme.py
# Palette de la maquette "Desktop Island" (v4) + QSS global.
# Fond #0A0A0C, cartes #141418 (coins 13px), bordures #242429,
# bleu NOVA #38BDF8, emeraude #38E8B0, orange #FF6B2B,
# gris secondaire #8E8E93, texte #F4F4F6.
# Nouveautes v4 : boutons retro (.retro-media-btn : bg #111318,
# bordure #2A3444, coins 4px, relief inset ; hover bordure
# #38BDF8 ; actif bg #0E2236 / texte #7DD3FC), badges media
# arrondis 4px, pill source mono 4px, icone VOL bleu / MUTE
# orange, bouton "+ Audio" #11151E, labels anneaux SYSTEM.
# ============================================================
from PySide6.QtGui import QColor

BG = QColor("#0A0A0C")         # fond encoche + tiroir
NOTCH_BG = QColor("#0A0A0C")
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
#HeaderTitle { font-size: 12px; font-weight: 600; color: #FFFFFF; }
#HeaderSub { color: #8E8E93; font-size: 11px; font-weight: 500; }
#Muted { color: #8E8E93; font-size: 11px; }
#Tiny { color: #6B6B76; font-size: 10px; }
#Mono, #MonoClock, #MonoVal, #MonoTemp, #MonoGreen, #MonoOrange,
#MonoTiny, #MonoInfo, #BatteryVal {
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
#MonoClock { font-size: 24px; font-weight: 700; letter-spacing: -0.5px;
    color: #FFFFFF; }
#MonoTemp { font-size: 24px; font-weight: 700; color: #FF6B2B; }
#MonoGreen { color: #38E8B0; font-size: 10px; }
#MonoOrange { color: #FF6B2B; font-size: 10px; }
#MonoTiny { color: #8E8E93; font-size: 10px; }
#MonoInfo { color: #38BDF8; font-size: 10px; }
#MonoWhite { color: rgba(255,255,255,204); font-size: 10px;
    font-family: 'JetBrains Mono', 'Consolas', monospace; }
#RingLabel { color: #8E8E93; font-size: 10px; font-weight: 600;
    letter-spacing: 1px; }
#BatteryVal { color: rgba(255,255,255,230); font-size: 11px; font-weight: 500; }
#CardLabel { color: #8E8E93; font-size: 10px; font-weight: 600;
    letter-spacing: 1px; }
#Card {
    background: #141418;
    border: 1px solid #242429;
    border-radius: 13px;
}
#BadgeGreen {
    background: rgba(56,232,176,38); color: #38E8B0; border: none;
    border-radius: 8px; font-size: 10px; padding: 1px 8px; font-weight: 600;
}
#BadgeBlue {
    background: rgba(56,189,248,38); color: #38BDF8;
    border: 1px solid rgba(56,189,248,77);
    border-radius: 8px; font-size: 10px; padding: 1px 8px;
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
#BadgeOrange {
    background: rgba(255,107,43,38); color: #FF6B2B; border: none;
    border-radius: 8px; font-size: 10px; padding: 1px 8px;
    font-family: 'JetBrains Mono', 'Consolas', monospace; font-weight: 600;
}
#SourcePill {
    background: rgba(56,189,248,38); color: #38BDF8;
    border: 1px solid rgba(56,189,248,77); border-radius: 4px;
    font-size: 10px; padding: 1px 8px;
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
#MediaBadgeGreen {
    background: rgba(56,232,176,38); color: #38E8B0; border: none;
    border-radius: 4px; font-size: 10px; padding: 1px 8px;
    font-family: 'JetBrains Mono', 'Consolas', monospace; font-weight: 600;
}
#MediaBadgeOrange {
    background: rgba(255,107,43,38); color: #FF6B2B; border: none;
    border-radius: 4px; font-size: 10px; padding: 1px 8px;
    font-family: 'JetBrains Mono', 'Consolas', monospace; font-weight: 600;
}
#VolIcon {
    color: #38BDF8; font-size: 10px;
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
#VolIconMuted {
    color: #FF6B2B; font-size: 10px;
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
QPushButton#AudioBtn {
    background: #11151E; color: #7DD3FC;
    border: 1px solid rgba(56,189,248,77); border-radius: 4px;
    font-size: 10px; padding: 2px 8px;
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
QPushButton#AudioBtn:hover { background: #19202E; }
QPushButton#RetroBtn {
    background: #111318; color: #D8E6F5;
    border: 1px solid #2A3444; border-radius: 4px;
    font-size: 10px; padding: 2px 8px;
    font-family: 'JetBrains Mono', 'Consolas', monospace;
}
QPushButton#RetroBtn:hover {
    background: #161C26; border-color: #38BDF8; color: #FFFFFF;
}
QPushButton#RetroBtn:pressed { background: #0D1015; margin-top: 1px; }
QPushButton#RetroBtn[retroActive="true"] {
    background: #0E2236; border-color: #38BDF8; color: #7DD3FC;
}
#DockPill {
    background: #121216; border: 1px solid #222228; border-radius: 17px;
}
QLineEdit {
    background: #0A0A0C; color: #F4F4F6;
    border: 1px solid rgba(255,255,255,26); border-radius: 8px;
    font-size: 11px; padding: 3px 8px;
}
QLineEdit:focus { border-color: #38E8B0; }
QLineEdit[expenseFocus="true"]:focus { border-color: #FF6B2B; }
QPushButton {
    background: #1C1C22; color: #F4F4F6;
    border: 1px solid rgba(255,255,255,26); border-radius: 9px;
    font-size: 11px; padding: 3px 10px;
}
QPushButton:hover { background: #25252E; }
QPushButton:disabled { color: #55555c; }
QPushButton#BoostBtn {
    background: #1E1E26; color: #FFFFFF;
    border: 1px solid rgba(255,255,255,26); border-radius: 8px;
    font-size: 11px; font-weight: 500;
}
QPushButton#BoostBtn:hover { background: #282832; }
QPushButton#RoundBtn {
    background: #1A1B20; color: #FFFFFF;
    border: 1px solid rgba(255,255,255,26); border-radius: 12px;
    font-size: 11px; font-weight: 500; padding: 2px 10px;
}
QPushButton#RoundBtn:hover { background: #24262E; }
QPushButton#PlayBtn {
    background: #38E8B0; color: #06120E; border: none;
    border-radius: 12px; font-size: 11px; font-weight: 700;
    padding: 2px 12px;
}
QPushButton#PlayBtn:hover { background: #4DF5C0; }
QPushButton#AddBtn {
    background: rgba(255,255,255,26); color: #FFFFFF;
    border: none; border-radius: 6px; font-size: 11px;
    padding: 1px 8px;
}
QPushButton#AddBtn:hover { background: rgba(255,255,255,38); }
QPushButton#LinkBtn {
    background: transparent; color: #8E8E93; border: none; font-size: 10px;
    padding: 0;
}
QPushButton#LinkBtn:hover { color: #FF6B2B; }
QProgressBar {
    background: #0A0A0C; border: none; border-radius: 3px;
}
QProgressBar::chunk { border-radius: 3px; }
QProgressBar#BarBlue::chunk { background: #38BDF8; }
QProgressBar#BarOrange::chunk { background: #FF6B2B; }
QProgressBar#BarGreen::chunk { background: #38E8B0; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical {
    background: transparent; width: 4px; margin: 0;
}
QScrollBar::handle:vertical {
    background: #2C2C35; border-radius: 2px; min-height: 20px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 4px; }
QScrollBar::handle:horizontal { background: #2C2C35; border-radius: 2px; }
QSlider::groove:horizontal {
    height: 4px; background: #232730; border-radius: 2px;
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
