"""Fenetre de parametres : theme, demarrage, raccourci, IA, transfert."""
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QSpinBox, QVBoxLayout,
)

from novadesk.security import secure_store
from novadesk.services import autostart


class SettingsDialog(QDialog):
    def __init__(self, settings, on_theme_changed=None, on_hotkey_changed=None,
                 on_ui_changed=None, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.on_theme_changed = on_theme_changed
        self.on_hotkey_changed = on_hotkey_changed
        self.setWindowTitle("NOVA DESK - Parametres")
        self.setModal(False)
        self.setMinimumWidth(430)

        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["dark", "light"])
        self.theme_combo.setCurrentText(settings.get("general.theme", "dark"))
        form.addRow("Theme", self.theme_combo)

        self.accent_edit = QLineEdit(settings.get("general.accent_color", "#7c6cff"))
        form.addRow("Couleur d'accent", self.accent_edit)

        self.autostart_box = QCheckBox("Demarrer NOVA DESK avec Windows")
        self.autostart_box.setChecked(settings.get("general.start_with_windows", False))
        form.addRow("", self.autostart_box)

        self.compact_box = QCheckBox("Demarrer en mode compact (encoche)")
        self.compact_box.setChecked(settings.get("general.start_compact", True))
        form.addRow("", self.compact_box)

        self.hover_box = QCheckBox("S'ouvre au survol de la souris (style Vayli)")
        self.hover_box.setChecked(settings.get("ui.hover_expand", True))
        form.addRow("", self.hover_box)

        self.leave_box = QCheckBox("Se replie quand la souris s'eloigne")
        self.leave_box.setChecked(settings.get("ui.collapse_on_leave", True))
        form.addRow("", self.leave_box)

        self.eyes_box = QCheckBox("Yeux dans l'encoche (suivent le curseur)")
        self.eyes_box.setChecked(settings.get("ui.notch_eyes", True))
        form.addRow("", self.eyes_box)

        self.opacity_spin = QSpinBox()
        self.opacity_spin.setRange(20, 100)
        self.opacity_spin.setSuffix(" %")
        self.opacity_spin.setValue(settings.get("ui.notch_opacity", 100))
        form.addRow("Opacite de l'encoche au repos", self.opacity_spin)

        self.hotkey_edit = QLineEdit(settings.get("hotkeys.toggle_panel", "Ctrl+Alt+N"))
        self.hotkey_edit.setPlaceholderText("ex : Ctrl+Alt+N")
        form.addRow("Raccourci global", self.hotkey_edit)

        self.stats_spin = QSpinBox()
        self.stats_spin.setRange(1, 30)
        self.stats_spin.setSuffix(" s")
        self.stats_spin.setValue(settings.get("stats.refresh_seconds", 2))
        form.addRow("Rafraichissement stats", self.stats_spin)

        lay.addLayout(form)

        ai_title = QLabel("Assistant IA (API compatible OpenAI / Mistral / Ollama)")
        ai_title.setObjectName("SectionTitle")
        lay.addWidget(ai_title)
        ai_form = QFormLayout()
        self.base_url = QLineEdit(settings.get("ai.base_url", ""))
        self.model = QLineEdit(settings.get("ai.model", ""))
        self.api_key = QLineEdit(secure_store.load_api_key())
        self.api_key.setEchoMode(QLineEdit.Password)
        self.api_key.setPlaceholderText("Stockee chiffree (DPAPI), jamais en clair")
        ai_form.addRow("URL de base", self.base_url)
        ai_form.addRow("Modele", self.model)
        ai_form.addRow("Cle API", self.api_key)
        lay.addLayout(ai_form)

        tr_title = QLabel("Transfert telephone - PC")
        tr_title.setObjectName("SectionTitle")
        lay.addWidget(tr_title)
        tr_form = QFormLayout()
        self.max_mb = QSpinBox()
        self.max_mb.setRange(1, 10240)
        self.max_mb.setSuffix(" Mo")
        self.max_mb.setValue(settings.get("transfer.max_file_mb", 500))
        self.session_min = QSpinBox()
        self.session_min.setRange(1, 240)
        self.session_min.setSuffix(" min")
        self.session_min.setValue(settings.get("transfer.session_minutes", 15))
        tr_form.addRow("Taille max par fichier", self.max_mb)
        tr_form.addRow("Duree de session", self.session_min)
        lay.addLayout(tr_form)

        buttons = QHBoxLayout()
        save_btn = QPushButton("Enregistrer")
        save_btn.setObjectName("Primary")
        cancel_btn = QPushButton("Annuler")
        save_btn.clicked.connect(self.save)
        cancel_btn.clicked.connect(self.reject)
        buttons.addStretch(1)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        lay.addLayout(buttons)

    def save(self):
        s = self.settings
        theme_changed = (
            s.get("general.theme") != self.theme_combo.currentText()
            or s.get("general.accent_color") != self.accent_edit.text().strip()
        )
        s.set("general.theme", self.theme_combo.currentText())
        s.set("general.accent_color", self.accent_edit.text().strip() or "#7c6cff")
        s.set("general.start_compact", self.compact_box.isChecked())
        s.set("ui.hover_expand", self.hover_box.isChecked())
        s.set("ui.collapse_on_leave", self.leave_box.isChecked())
        s.set("ui.notch_eyes", self.eyes_box.isChecked())
        s.set("ui.notch_opacity", self.opacity_spin.value())
        s.set("hotkeys.toggle_panel", self.hotkey_edit.text().strip() or "Ctrl+Alt+N")
        s.set("stats.refresh_seconds", self.stats_spin.value())
        s.set("ai.base_url", self.base_url.text().strip())
        s.set("ai.model", self.model.text().strip())
        s.set("transfer.max_file_mb", self.max_mb.value())
        s.set("transfer.session_minutes", self.session_min.value())

        if self.autostart_box.isChecked() != s.get("general.start_with_windows"):
            ok = autostart.set_autostart(self.autostart_box.isChecked())
            if not ok:
                QMessageBox.warning(
                    self, "Parametres",
                    "Le demarrage automatique n'est disponible que sous Windows.",
                )
        s.set("general.start_with_windows", self.autostart_box.isChecked())

        if self.api_key.text().strip():
            secure_store.store_api_key(self.api_key.text().strip())
        else:
            secure_store.clear_api_key()

        if theme_changed and self.on_theme_changed:
            self.on_theme_changed()
        if self.on_hotkey_changed:
            self.on_hotkey_changed(self.hotkey_edit.text().strip())
        if self.on_ui_changed:
            self.on_ui_changed()
        self.accept()
