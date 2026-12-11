"""Module Transfert telephone <-> PC : QR code, partage, reception."""
import socket

import qrcode
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton, QVBoxLayout,
    QWidget,
)

from novadesk.modules.file_transfer.transfer_service import TransferService
from novadesk.utils import format_bytes, open_in_explorer


def local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


class TransferPage(QWidget):
    def __init__(self, settings, received_dir, share_dir, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.service = TransferService(
            received_dir=received_dir,
            share_dir=share_dir,
            max_file_mb=settings.get("transfer.max_file_mb", 500),
            session_minutes=settings.get("transfer.session_minutes", 15),
        )
        self.session_timer = QTimer(self)
        self.session_timer.setSingleShot(True)
        self.session_timer.timeout.connect(self.stop_server)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        title = QLabel("Transfert telephone - PC")
        title.setObjectName("PanelTitle")
        lay.addWidget(title)

        self.info = QLabel(
            "Les deux appareils doivent etre sur le meme reseau Wi-Fi. "
            "Le serveur n'est actif que pendant une session : code temporaire "
            "obligatoire, expiration automatique."
        )
        self.info.setObjectName("Muted")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)

        top = QHBoxLayout()
        self.start_btn = QPushButton("Demarrer une session")
        self.start_btn.setObjectName("Primary")
        self.start_btn.clicked.connect(self.start_session)
        self.stop_btn = QPushButton("Arreter")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_server)
        top.addWidget(self.start_btn)
        top.addWidget(self.stop_btn)
        top.addStretch(1)
        lay.addLayout(top)

        mid = QHBoxLayout()
        qr_box = QVBoxLayout()
        self.qr = QLabel("QR code affiche ici\napres demarrage d'une session")
        self.qr.setAlignment(Qt.AlignCenter)
        self.qr.setMinimumSize(160, 160)
        qr_box.addWidget(self.qr)
        mid.addLayout(qr_box)

        right = QVBoxLayout()
        self.url_label = QLabel("-")
        self.code_label = QLabel("-")
        self.session_label = QLabel("")
        self.session_label.setObjectName("Muted")
        self.session_label.setWordWrap(True)
        right.addWidget(QLabel("Adresse :"))
        right.addWidget(self.url_label)
        right.addWidget(QLabel("Code :"))
        right.addWidget(self.code_label)
        right.addWidget(self.session_label)
        right.addStretch(1)
        mid.addLayout(right, 1)
        lay.addLayout(mid)

        received_title = QLabel("Fichiers recus")
        received_title.setObjectName("SectionTitle")
        lay.addWidget(received_title)
        self.received_list = QListWidget()
        lay.addWidget(self.received_list, 1)

        bottom = QHBoxLayout()
        add_btn = QPushButton("Partager un fichier du PC")
        add_btn.clicked.connect(self.add_shared_file)
        open_btn = QPushButton("Ouvrir le dossier de reception")
        open_btn.clicked.connect(lambda: open_in_explorer(self.service.received_dir))
        bottom.addWidget(add_btn)
        bottom.addWidget(open_btn)
        bottom.addStretch(1)
        lay.addLayout(bottom)

        self.service.on_received_callback = self._on_received
        self.refresh_received()

    def start_session(self):
        self.service.max_file_mb = self.settings.get("transfer.max_file_mb", 500)
        self.service.session_minutes = self.settings.get("transfer.session_minutes", 15)
        self.service.start(host_ip=local_ip(), port=8765)
        self._after_started()
        minutes = self.service.session_minutes
        self.session_timer.start(minutes * 60 * 1000)

    def _after_started(self):
        url, code = self.service.url, self.service.session.code
        self.url_label.setText(url)
        self.code_label.setText(code)
        self.session_label.setText(
            f"Session active {self.service.session_minutes} min.\n"
            "Scannez le QR code ou ouvrez l'adresse dans le navigateur du telephone."
        )
        img = qrcode.make(url)
        qr_file = self.service.received_dir.parent.parent / "temp" / "qr_session.png"
        qr_file.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(qr_file))
        pix = QPixmap(str(qr_file))
        self.qr.setPixmap(
            pix.scaled(160, 160)
        )
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

    def stop_server(self):
        self.service.stop()
        self.session_timer.stop()
        self.qr.clear()
        self.qr.setText("Session terminee")
        self.url_label.setText("-")
        self.code_label.setText("-")
        self.session_label.setText("")
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def add_shared_file(self):
        from PySide6.QtWidgets import QFileDialog
        paths, _ = QFileDialog.getOpenFileNames(self, "Fichiers a partager")
        for p in paths:
            from pathlib import Path
            if not self.service.add_shared_file(Path(p)):
                QMessageBox.warning(self, "Transfert", f"Impossible de partager : {p}")
        QMessageBox.information(
            self, "Transfert",
            "Fichiers proposes au telephone. Ils resteront accessibles "
            "pendant la session active.",
        )

    def _on_received(self, name, size):
        self.refresh_received()
        self.session_label.setText(f"Recu : {name} ({format_bytes(size)})")

    def refresh_received(self):
        self.received_list.clear()
        for p in sorted(self.service.received_dir.iterdir()):
            if p.is_file():
                self.received_list.addItem(f"{p.name}  -  {format_bytes(p.stat().st_size)}")
