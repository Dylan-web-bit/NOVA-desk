"""Systeme de themes : sombre, clair, personnalise (couleur d'accent)."""

DARK = {
    "bg": "#16161c",
    "surface": "#1f1f27",
    "surface2": "#282833",
    "border": "#33333f",
    "text": "#e9e9f0",
    "muted": "#9a9aab",
}

LIGHT = {
    "bg": "#f4f4f8",
    "surface": "#ffffff",
    "surface2": "#ececf2",
    "border": "#d9d9e3",
    "text": "#1c1c24",
    "muted": "#6a6a7a",
}

def palette(name: str, accent: str) -> dict:
    base = dict(DARK if name != "light" else LIGHT)
    base["accent"] = accent or "#7c6cff"
    base["name"] = name
    return base


def build_qss(name: str, accent: str) -> str:
    c = palette(name, accent)
    return f"""
QWidget {{
    background: {c['bg']};
    color: {c['text']};
    font-family: 'Segoe UI', 'Inter', sans-serif;
    font-size: 13px;
}}
QDialog {{ background: {c['bg']}; }}
#Root {{
    background: {c['surface']};
    border: 1px solid {c['border']};
    border-radius: 14px;
}}
QLabel {{ background: transparent; }}
#PanelTitle {{ font-size: 16px; font-weight: 600; }}
#Muted {{ color: {c['muted']}; }}
#SectionTitle {{ color: {c['muted']}; font-size: 11px; font-weight: 600;
    letter-spacing: 1px; text-transform: uppercase; }}
#CompactBrand {{ color: {c['accent']}; font-weight: 700; font-size: 14px; }}
#CompactActivity {{ color: {c['muted']}; font-size: 12px; }}
QPushButton#Tile {{
    font-size: 14px; padding: 8px; border-radius: 12px;
}}
QPushButton#Tile:hover {{ background: {c['surface2']}; border-color: {c['accent']}; }}
#TimerDigits {{ font-size: 40px; font-weight: 600; }}

QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QComboBox {{
    background: {c['surface2']};
    border: 1px solid {c['border']};
    border-radius: 8px;
    padding: 6px 8px;
    selection-background-color: {c['accent']};
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 1px solid {c['accent']};
}}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox QAbstractItemView {{
    background: {c['surface2']}; border: 1px solid {c['border']};
    selection-background-color: {c['accent']};
}}

QPushButton {{
    background: {c['surface2']};
    border: 1px solid {c['border']};
    border-radius: 8px;
    padding: 6px 12px;
}}
QPushButton:hover {{ border-color: {c['accent']}; }}
QPushButton:pressed {{ background: {c['surface']}; }}
QPushButton#Primary {{
    background: {c['accent']}; border: none; color: #ffffff; font-weight: 600;
}}
QPushButton#Primary:hover {{ opacity: 0.9; }}
QPushButton#Danger {{ color: #e5484d; }}
QPushButton#Ghost {{ background: transparent; border: none; color: {c['muted']}; }}
QPushButton#Ghost:hover {{ color: {c['text']}; }}

QListWidget, QListView {{
    background: {c['surface']};
    border: 1px solid {c['border']};
    border-radius: 10px;
    padding: 4px;
}}
QListWidget::item {{ border-radius: 6px; padding: 6px; }}
QListWidget::item:selected {{ background: {c['surface2']}; }}

QProgressBar {{
    background: {c['surface2']};
    border: none;
    border-radius: 5px;
    height: 10px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 5px; }}

QSlider::groove:horizontal {{
    height: 6px; background: {c['surface2']}; border-radius: 3px;
}}
QSlider::handle:horizontal {{
    width: 14px; height: 14px; margin: -5px 0;
    background: {c['accent']}; border-radius: 7px;
}}

QMenu {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px; }}
QMenu::item:selected {{ background: {c['surface2']}; }}

QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 4px; min-height: 24px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}

QToolTip {{
    background: {c['surface2']}; color: {c['text']};
    border: 1px solid {c['border']}; border-radius: 6px; padding: 4px;
}}
"""
