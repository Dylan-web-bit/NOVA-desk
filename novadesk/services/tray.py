"""Icone de zone de notification : acces permanent, masquage/affichage."""
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from novadesk.core.logging_setup import get_child

log = get_child("tray")


class TrayService(QSystemTrayIcon):
    def __init__(self, panel, icon_path=None, settings_action=None, parent=None):
        icon = QIcon(str(icon_path)) if icon_path else QIcon()
        super().__init__(icon, parent)
        self.panel = panel
        menu = QMenu()
        act_toggle = QAction("Afficher / masquer", menu)
        act_toggle.triggered.connect(panel.toggle)
        act_settings = QAction("Parametres...", menu)
        if settings_action is not None:
            act_settings.triggered.connect(settings_action)
        else:
            act_settings.setEnabled(False)
        act_quit = QAction("Quitter NOVA DESK", menu)
        act_quit.triggered.connect(self._quit)
        menu.addAction(act_toggle)
        menu.addAction(act_settings)
        menu.addSeparator()
        menu.addAction(act_quit)
        self.setContextMenu(menu)
        self.activated.connect(self._on_activated)
        self.setToolTip("NOVA DESK")

    def _on_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.panel.toggle()

    def _quit(self):
        from PySide6.QtWidgets import QApplication
        self.hide()
        QApplication.quit()

    def notify(self, title, message, msecs=4000):
        self.showMessage(title, message, QSystemTrayIcon.Information, msecs)
