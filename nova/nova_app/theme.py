# ============================================================
# NOVA - theme.py
# Palette exacte demandee + QSS global de l'application.
# ============================================================
from PySide6.QtGui import QColor

BG = QColor("#08080A")        # fond noir profond
CARD = QColor("#121215")      # cartes anthracite tres sombre
BORDER = QColor("#222226")    # bordures fines subtiles
TEXT = QColor("#FFFFFF")      # texte blanc pur
MUTED = QColor("#9aa0aa")     # texte secondaire
ACCENT = QColor("#00F5D4")    # cyan / vert emeraude (assistant)
ORANGE = QColor("#FF6B2B")    # interrupteurs actifs / alertes

QSS = """
* { color: #FFFFFF; font-family: 'Segoe UI', sans-serif; }
#Root { background: transparent; }
QPushButton#DockBtn {
    background: #121215; color: #9aa0aa;
    border: 1px solid #222226; border-radius: 17px;
    font-size: 15px; padding: 0;
}
QPushButton#DockBtn:hover { border-color: #00F5D4; }
QPushButton#DockBtn:checked {
    background: #FFFFFF; color: #08080A;
    border: 2px solid #FFFFFF; font-weight: 700;
}
#Card {
    background: #121215;
    border: 1px solid #222226;
    border-radius: 14px;
}
#ToolTitle {
    color: #00F5D4; font-size: 10px; font-weight: 600;
    letter-spacing: 1px;
}
#Muted { color: #9aa0aa; font-size: 11px; }
#BigClock { font-size: 34px; font-weight: 700; }
#HeaderTitle { font-size: 14px; font-weight: 700; }
#BatteryGreen { color: #00F5D4; font-weight: 700; }
#BatteryOrange { color: #FF6B2B; font-weight: 700; }
QLineEdit, QTextEdit, QDoubleSpinBox {
    background: #121215; color: #FFFFFF;
    border: 1px solid #222226; border-radius: 8px;
    font-size: 11px; padding: 3px 6px;
}
QLineEdit:focus, QTextEdit:focus { border-color: #00F5D4; }
QPushButton {
    background: #121215; color: #FFFFFF;
    border: 1px solid #222226; border-radius: 8px;
    font-size: 11px; padding: 4px 10px;
}
QPushButton:hover { border-color: #00F5D4; }
QPushButton#Accent {
    background: #00F5D4; color: #08080A; font-weight: 700;
    border: none;
}
QPushButton#Accent:hover { background: #33FFDE; }
QPushButton#Orange {
    background: #FF6B2B; color: #08080A; font-weight: 700;
    border: none;
}
QProgressBar {
    background: #121215; border: 1px solid #222226;
    border-radius: 6px; height: 10px; text-align: center;
    color: #9aa0aa; font-size: 8px;
}
QProgressBar::chunk { background: #00F5D4; border-radius: 5px; }
QListWidget {
    background: #121215; border: 1px solid #222226;
    border-radius: 10px; font-size: 11px;
}
QListWidget::item { padding: 3px 6px; }
QListWidget::item:selected { background: #222226; }
"""
