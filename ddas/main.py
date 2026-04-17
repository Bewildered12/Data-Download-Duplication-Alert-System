"""
main.py — DDAS Application Entry Point

Launches the system-tray application that ties together:
- File system monitoring (monitor.py)
- SHA-256 hashing (hasher.py)
- Duplicate detection (database.py)
- User alerts (ui.py)
"""

import os
import sys

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QIcon, QPixmap, QPainter, QColor, QFont
from PyQt6.QtWidgets import (
    QApplication,
    QMenu,
    QSystemTrayIcon,
    QMessageBox,
)

from . import database
from .hasher import HashWorker, MIN_FILE_SIZE
from .monitor import FolderMonitor
from .ui import DashboardWindow


# ═════════════════════════════════════════════════════════════════════
#  Tray-icon helper (generates a simple coloured icon on the fly so we
#  don't need an external .ico file).
# ═════════════════════════════════════════════════════════════════════

def _make_tray_icon(letter: str = "D", bg: str = "#89b4fa", fg: str = "#1e1e2e") -> QIcon:
    """Create a 64×64 icon with a letter badge."""
    pix = QPixmap(64, 64)
    pix.fill(QColor(bg))
    painter = QPainter(pix)
    painter.setPen(QColor(fg))
    painter.setFont(QFont("Segoe UI", 36, QFont.Weight.Bold))
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, letter)
    painter.end()
    return QIcon(pix)


# ═════════════════════════════════════════════════════════════════════
#  Main Application Class
# ═════════════════════════════════════════════════════════════════════

class DDASApp:
    """
    Manages the system-tray icon, monitoring lifecycle, and hashing
    pipeline.
    """

    def __init__(self, app: QApplication):
        self.app = app
        self._workers: list[HashWorker] = []

        # Initialise the database
        database.initialize_database()

        # Build the ignore set from DB
        self._ignore_exts = set(database.get_ignore_extensions())

        # Load monitored folders from DB
        self._monitored_folders = database.get_monitored_folders()
        if not self._monitored_folders:
            # Fallback to system default if list is empty
            from .monitor import _get_default_downloads_folder
            default_path = _get_default_downloads_folder()
            database.add_monitored_folder(default_path)
            self._monitored_folders = [default_path]

        # ── Dashboard Window ─────────────────────────────────────────
        self.dashboard = DashboardWindow()
        self.dashboard.toggle_monitoring.connect(self._toggle_monitoring)
        self.dashboard.settings_changed.connect(self._on_settings_changed)

        # ── System-tray icon ─────────────────────────────────────────
        self.tray = QSystemTrayIcon(_make_tray_icon(), parent=None)
        self.tray.setToolTip("DDAS Control Center")
        self.tray.activated.connect(self._on_tray_activated)

        # ── Context menu ─────────────────────────────────────────────
        self._menu = QMenu()
        
        show_dash_action = self._menu.addAction("Open Dashboard")
        show_dash_action.triggered.connect(self.dashboard.show)
        self._menu.addSeparator()

        self._toggle_action = self._menu.addAction("Start Monitoring")
        self._toggle_action.triggered.connect(self._toggle_monitoring)

        self._settings_action = self._menu.addAction("Settings")
        self._settings_action.triggered.connect(self.dashboard.showNormal)

        self._menu.addSeparator()

        self._quit_action = self._menu.addAction("Quit")
        self._quit_action.triggered.connect(self._quit)

        self.tray.setContextMenu(self._menu)
        self.tray.show()

        # ── File monitor ─────────────────────────────────────────────
        self.monitor = FolderMonitor(
            on_new_file=self._on_new_file,
            watch_paths=self._monitored_folders,
            ignore_extensions=self._ignore_exts,
            min_file_size=MIN_FILE_SIZE,
        )

        # Poll for debounced files every second
        self._poll_timer = QTimer()
        self._poll_timer.setInterval(1000)
        self._poll_timer.timeout.connect(self._poll_ready_files)

        # Auto-start monitoring
        self._start_monitoring()

    # ── Monitoring controls ──────────────────────────────────────────

    def _start_monitoring(self):
        self.monitor.start()
        self._poll_timer.start()
        self._toggle_action.setText("Stop Monitoring")
        self.tray.setIcon(_make_tray_icon("D", "#a6e3a1"))
        
        self.dashboard.update_status(True)
        self.dashboard.log_activity("Shield activated. Monitoring folders...")
        
        count = len(self._monitored_folders)
        self.tray.setToolTip(f"DDAS — Monitoring {count} folders")

    def _stop_monitoring(self):
        self._poll_timer.stop()
        self.monitor.stop()
        self._toggle_action.setText("Start Monitoring")
        self.tray.setIcon(_make_tray_icon("D", "#89b4fa"))
        self.dashboard.update_status(False)
        self.dashboard.log_activity("Shield paused.", level="warn")

    def _toggle_monitoring(self):
        if self.monitor.is_running:
            self._stop_monitoring()
        else:
            self._start_monitoring()

    # ── File handling pipeline ───────────────────────────────────────

    def _poll_ready_files(self):
        """Called every second — drain the debounce queue."""
        ready = self.monitor.handler.pop_ready_files()
        for path in ready:
            self._on_new_file(path)

    def _on_new_file(self, file_path: str):
        """Start hashing a newly-downloaded file in a background thread."""
        fname = os.path.basename(file_path)
        self.dashboard.log_activity(f"Processing: {fname}")
        
        worker = HashWorker(file_path)
        worker.finished.connect(self._on_hash_complete)
        worker.error.connect(self._on_hash_error)
        self._workers.append(worker)
        worker.start()

    def _on_hash_complete(self, file_path: str, file_hash: str):
        """Check the hash against the registry and alert or register."""
        fname = os.path.basename(file_path)
        existing = database.lookup_hash(file_hash)
        
        if existing:
            self.dashboard.log_activity(f"DUPLICATE DETECTED: {fname}", level="warn")
            database.add_to_queue(file_path, file_hash)
            self.dashboard.refresh_queue()
            self.tray.showMessage("DDAS", f"Duplicate detected: {fname}. Added to Action Queue.", QSystemTrayIcon.MessageIcon.Warning, 3000)
        else:
            try:
                size_mb = round(os.path.getsize(file_path) / (1024 * 1024), 2)
            except OSError:
                size_mb = 0.0
            
            database.insert_record(
                file_hash=file_hash,
                file_name=fname,
                file_size_mb=size_mb,
                local_path=file_path,
            )
            self.dashboard.log_activity(f"Registered: {fname}")
            self.dashboard.refresh_stats()
            
            self.tray.showMessage("DDAS", f"New file registered: {fname}", QSystemTrayIcon.MessageIcon.Information, 2000)

        # Clean up finished workers
        self._workers = [w for w in self._workers if w.isRunning()]

    def _on_hash_error(self, msg: str):
        self.tray.showMessage(
            "DDAS — Error", msg, QSystemTrayIcon.MessageIcon.Warning, 4000
        )

    # ── Other actions ────────────────────────────────────────────────

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            if self.dashboard.isVisible():
                self.dashboard.hide()
            else:
                self.dashboard.showNormal()
                self.dashboard.activateWindow()

    def _on_settings_changed(self):
        """Called when settings apply from within the dashboard."""
        # Refresh ignore set
        self._ignore_exts = set(database.get_ignore_extensions())
        self.monitor.handler.ignore_extensions = self._ignore_exts
        
        # Check if monitored folders list changed
        new_folders = database.get_monitored_folders()
        if set(new_folders) != set(self._monitored_folders):
            self._monitored_folders = new_folders
            self._restart_monitor()

    def _restart_monitor(self):
        """Stop the current monitor and restart it on the new paths."""
        was_running = self.monitor.is_running
        self._stop_monitoring()
        
        # Re-initialize monitor with new list of paths
        self.monitor = FolderMonitor(
            on_new_file=self._on_new_file,
            watch_paths=self._monitored_folders,
            ignore_extensions=self._ignore_exts,
            min_file_size=MIN_FILE_SIZE,
        )
        
        if was_running:
            self._start_monitoring()
        else:
            # Update the tray tool tip if it wasn't running
            count = len(self._monitored_folders)
            self.tray.setToolTip(f"DDAS — Monitoring {count} folders")


    def _quit(self):
        self._stop_monitoring()
        self.tray.hide()
        self.app.quit()


# ═════════════════════════════════════════════════════════════════════
#  Entry Point
# ═════════════════════════════════════════════════════════════════════

def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # keep running in tray

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(
            None,
            "DDAS",
            "System tray is not available on this system. Cannot start DDAS.",
        )
        sys.exit(1)

    ddas = DDASApp(app)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
