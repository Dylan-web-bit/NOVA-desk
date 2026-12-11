"""Module Notes : liste, recherche, categories, edition, sauvegarde auto."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout,
    QWidget,
)

from novadesk.utils import format_duration


class NotesPage(QWidget):
    def __init__(self, repo, parent=None):
        super().__init__(parent)
        self.repo = repo
        self.current_id = None
        self._loading = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher une note...")
        self.search.textChanged.connect(self.refresh_list)
        self.category_filter = QComboBox()
        self.category_filter.addItem("Toutes")
        self.category_filter.currentTextChanged.connect(self.refresh_list)
        top.addWidget(self.search, 1)
        top.addWidget(self.category_filter)
        lay.addLayout(top)

        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._on_select)
        lay.addWidget(self.list, 45)

        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Titre de la note")
        lay.addWidget(self.title_edit)

        self.body_edit = QPlainTextEdit()
        self.body_edit.setPlaceholderText("Contenu de la note...")
        lay.addWidget(self.body_edit, 55)

        bottom = QHBoxLayout()
        new_btn = QPushButton("+ Nouvelle note")
        new_btn.setObjectName("Primary")
        new_btn.clicked.connect(self.create_note)
        del_btn = QPushButton("Supprimer")
        del_btn.setObjectName("Danger")
        del_btn.clicked.connect(self.delete_note)
        self.cat_edit = QComboBox()
        self.cat_edit.setEditable(True)
        self.cat_edit.setPlaceholderText("Categorie")
        self.status = QLabel("")
        self.status.setObjectName("Muted")
        bottom.addWidget(new_btn)
        bottom.addWidget(del_btn)
        bottom.addWidget(self.cat_edit, 1)
        bottom.addStretch(1)
        bottom.addWidget(self.status)
        lay.addLayout(bottom)

        self.save_timer = QTimer(self)
        self.save_timer.setInterval(800)
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(self._save_current)
        for w in (self.title_edit, self.body_edit, self.cat_edit):
            if hasattr(w, "textChanged"):
                w.textChanged.connect(self.save_timer.start)
            else:
                w.currentTextChanged.connect(self.save_timer.start)

        self.refresh_list()

    # --- liste ---------------------------------------------------------
    def refresh_list(self):
        self._loading = True
        self.list.clear()
        for note in self.repo.list_all(
            self.search.text().strip(), self.category_filter.currentText()
        ):
            title = note["title"] or "(sans titre)"
            preview = (note["body"] or "")[:60].replace("\n", " ")
            item = QListWidgetItem(f"{title}\n{note['category']}  -  {preview}")
            item.setData(Qt.UserRole, note["id"])
            self.list.addItem(item)
        self._refresh_categories()
        self._loading = False
        if self.list.count() == 0:
            self.current_id = None
            self.title_edit.clear()
            self.body_edit.clear()

    def _refresh_categories(self):
        current = self.category_filter.currentText()
        self.category_filter.blockSignals(True)
        self.category_filter.clear()
        self.category_filter.addItem("Toutes")
        self.category_filter.addItems(self.repo.categories())
        if current:
            idx = self.category_filter.findText(current)
            self.category_filter.setCurrentIndex(max(0, idx))
        self.category_filter.blockSignals(False)

    def _on_select(self, current, _previous):
        if self._loading or current is None:
            return
        self.save_timer.stop()
        self._save_current()
        note_id = current.data(Qt.UserRole)
        note = self.repo.get(note_id)
        if note:
            self.current_id = note_id
            self._loading = True
            self.title_edit.setText(note["title"])
            self.body_edit.setPlainText(note["body"])
            idx = self.cat_edit.findText(note["category"])
            if idx >= 0:
                self.cat_edit.setCurrentIndex(idx)
            else:
                self.cat_edit.setCurrentText(note["category"])
            self._loading = False

    # --- actions -------------------------------------------------------
    def create_note(self):
        title, ok = QInputDialog.getText(self, "Nouvelle note", "Titre :")
        if not ok:
            return
        self.current_id = self.repo.create(title.strip())
        self.refresh_list()
        for row in range(self.list.count()):
            if self.list.item(row).data(Qt.UserRole) == self.current_id:
                self.list.setCurrentRow(row)
                break

    def delete_note(self):
        if self.current_id is None:
            return
        confirm = QMessageBox.question(
            self, "Confirmation",
            "Supprimer definitivement cette note ?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if confirm != QMessageBox.Yes:
            return
        self.repo.delete(self.current_id)
        self.current_id = None
        self.refresh_list()

    def _save_current(self):
        if self.current_id is None or self._loading:
            return
        self.repo.update(
            self.current_id,
            self.title_edit.text().strip(),
            self.body_edit.toPlainText(),
            (self.cat_edit.currentText() or "General").strip() or "General",
        )
        self.status.setText("Enregistre")
        QTimer.singleShot(1500, lambda: self.status.setText(""))
        row = self.list.currentRow()
        if row >= 0:
            self.refresh_list()
            if row < self.list.count():
                self.list.setCurrentRow(row)
                self.current_id = self.repo.get(self.current_id)["id"] or self.current_id
