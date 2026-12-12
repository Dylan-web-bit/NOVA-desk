"""Assemblage NOVA DESK : services, modules, panneau, cycle de vie."""
import sys

from PySide6.QtWidgets import QApplication

from novadesk import APP_NAME, __version__
from novadesk.core.errors import install_excepthook
from novadesk.utils import format_duration
from novadesk.core.logging_setup import get_child
from novadesk.core.paths import ensure_dirs, asset_path
from novadesk.core.settings import Settings
from novadesk.database.db import Database
from novadesk.modules.ai_assistant.assistant import AssistantEngine
from novadesk.modules.media_controls import media
from novadesk.modules.notes.notes_repository import NotesRepository
from novadesk.modules.system_stats.stats_worker import StatsWorker, collect_once
from novadesk.modules.timer.timer_engine import TimerEngine
from novadesk.security.confirmation import ConfirmationGate
from novadesk.services.hotkeys import GlobalHotkeyManager
from novadesk.services.tray import TrayService
from novadesk.ui import theme
from novadesk.ui.ai_page import AIPage
from novadesk.ui.control_page import ControlPage
from novadesk.ui.home_page import HomePage
from novadesk.ui.main_panel import MainPanel
from novadesk.ui.media_page import MediaPage
from novadesk.ui.notes_page import NotesPage
from novadesk.ui.stats_page import StatsPage
from novadesk.ui.timer_page import TimerPage
from novadesk.ui.transfer_page import TransferPage

log = get_child("app")


class NovaDeskApp:
    def __init__(self, argv):
        self.qapp = QApplication(argv)
        self.qapp.setApplicationName(APP_NAME)
        self.qapp.setApplicationVersion(__version__)
        self.qapp.setQuitOnLastWindowClosed(False)

        self.settings = Settings()
        self._apply_theme()
        self._notify = lambda title, message, **kwargs: None

        self.dirs = ensure_dirs()
        self.db = Database(self.dirs["data"] / "novadesk.db")
        self.gate = ConfirmationGate()

        self.stats_worker = StatsWorker(
            interval=self.settings.get("stats.refresh_seconds", 2)
        )
        stats_page = StatsPage(
            show_temperatures=self.settings.get("stats.show_temperatures", True)
        )
        self.stats_worker.updated.connect(stats_page.update_stats)
        self.stats_worker.start()

        notes_repo = NotesRepository(self.db)
        self.pages = {
            "notes": NotesPage(notes_repo),
            "stats": stats_page,
            "control": ControlPage(),
            "media": MediaPage(),
            "transfer": TransferPage(
                self.settings, self.dirs["received"], self.dirs["share"]
            ),
        }

        self.timer_engine = TimerEngine()
        self.pages["timer"] = TimerPage(self.timer_engine, notify=self._notify)

        tools_impl = {
            "get_pc_stats": self._tool_pc_stats,
            "create_note": notes_repo.create,
            "set_volume": media.send_key_direction,
        }
        self.engine = AssistantEngine(
            self.settings, self.gate, tools_impl, db=self.db
        )
        self.pages["ai"] = AIPage(self.engine, self.gate)

        self.panel = MainPanel(
            self.pages,
            self.settings,
            settings_requested=self.open_settings,
        )
        placeholder = self.panel.stack.widget(0)
        self.panel.stack.removeWidget(placeholder)
        placeholder.deleteLater()
        self.pages["home"] = HomePage(self.panel.show_page)
        self.panel.stack.insertWidget(0, self.pages["home"])
        self.panel.stack.setCurrentIndex(0)
        self.panel.hover_expand = self.settings.get("ui.hover_expand", True)
        self.panel.collapse_on_leave = self.settings.get("ui.collapse_on_leave", True)
        self.panel.notch_eyes = self.settings.get("ui.notch_eyes", True)
        self.panel.notch_opacity = self.settings.get("ui.notch_opacity", 100)
        self.panel._apply_notch_style()
        self.tray = TrayService(self.panel, settings_action=self.open_settings)
        self._notify = self.tray.notify

        self.panel.restore_position()
        if not self.settings.get("general.start_compact", True):
            self.panel.expand()
        self.panel.show_animated()

        self.timer_engine.tick.connect(
            lambda remaining: self.panel.set_activity("⏱ " + format_duration(remaining))
        )
        self.timer_engine.state_changed.connect(
            lambda state: self.panel.set_activity(None) if state == "idle" else None
        )

        self.hotkeys = GlobalHotkeyManager()
        self.hotkeys.pressed.connect(self._on_hotkey)
        self.hotkeys.register(
            "toggle_panel", self.settings.get("hotkeys.toggle_panel", "Ctrl+Alt+N")
        )
        install_excepthook(notify=self._notify)

        icon_file = asset_path("novadesk.png")
        if icon_file.exists():
            from PySide6.QtGui import QIcon
            app_icon = QIcon(str(icon_file))
            self.qapp.setWindowIcon(app_icon)
            self.tray.setIcon(app_icon)

    def _on_hotkey(self, name):
        if name == "toggle_panel":
            self.panel.toggle()

    def _on_timer_finished(self):
        if self.settings.get("timer.notify_when_done", True):
            self._notify("Minuteur NOVA DESK", "Le temps imparti est ecoule !")

    def _apply_theme(self):
        self.qapp.setStyleSheet(
            theme.build_qss(
                self.settings.get("general.theme", "dark"),
                self.settings.get("general.accent_color", "#7c6cff"),
            )
        )

    def on_theme_changed(self):
        self._apply_theme()

    def on_hotkey_changed(self, combo):
        self.hotkeys.register("toggle_panel", combo)

    def _tool_pc_stats(self):
        data = collect_once()
        data.pop("temperatures", None)
        data.pop("battery_secsleft", None)
        return data

    def open_settings(self):
        from novadesk.ui.settings_dialog import SettingsDialog
        dialog = SettingsDialog(
            self.settings,
            on_theme_changed=self.on_theme_changed,
            on_hotkey_changed=self.on_hotkey_changed,
            on_ui_changed=self.on_ui_changed,
            parent=self.panel,
        )
        dialog.exec()

    def on_ui_changed(self):
        self.panel.hover_expand = self.settings.get("ui.hover_expand", True)
        self.panel.collapse_on_leave = self.settings.get("ui.collapse_on_leave", True)
        self.panel.notch_eyes = self.settings.get("ui.notch_eyes", True)
        self.panel.notch_opacity = self.settings.get("ui.notch_opacity", 100)
        self.panel._apply_notch_style()

    def run(self):
        log.info("NOVA DESK %s demarre.", __version__)
        return self.qapp.exec()


def main():
    app = NovaDeskApp(sys.argv)
    return app.run()
