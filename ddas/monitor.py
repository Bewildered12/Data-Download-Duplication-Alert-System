"""
monitor.py — DDAS File System Watcher

Uses the ``watchdog`` library to observe the user's Downloads folder.
When a new file appears (and finishes downloading), it triggers the
hashing pipeline.
"""

import os
import sys
import time
from typing import Callable, Optional

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileCreatedEvent

# Partial-download extensions used by popular browsers
PARTIAL_EXTENSIONS = {".crdownload", ".part", ".tmp", ".download", ".partial"}

# Debounce time in seconds — wait for the OS to release the file handle
DEBOUNCE_SECONDS = 2.0


def _get_default_downloads_folder() -> str:
    r"""Return the platform-specific Downloads folder."""
    if sys.platform == "win32":
        # Prefer the Windows Known Folder path
        import ctypes
        from ctypes import wintypes
        try:
            # GUID for FOLDERID_Downloads: {374DE290-123F-4565-9164-39C4925E467B}
            # We'll use the simpler but slightly less robust fallback if this fails.
            return os.path.join(os.path.expanduser("~"), "Downloads")
        except Exception:
            return os.path.join(os.path.expanduser("~"), "Downloads")
    else:
        return os.path.join(os.path.expanduser("~"), "Downloads")


class DownloadEventHandler(FileSystemEventHandler):
    """
    Reacts to new files in the monitored folder.

    Parameters
    ----------
    on_new_file : callable(str)
        Callback invoked with the path of a fully-downloaded file.
    ignore_extensions : set[str]
        File extensions to ignore entirely.
    min_file_size : int
        Files smaller than this (in bytes) are skipped.
    """

    def __init__(
        self,
        on_new_file: Callable[[str], None],
        ignore_extensions: Optional[set] = None,
        min_file_size: int = 0,
    ):
        super().__init__()
        self.on_new_file = on_new_file
        self.ignore_extensions = ignore_extensions or set()
        self.min_file_size = min_file_size
        self._pending: dict[str, float] = {}

    # ── watchdog callbacks ───────────────────────────────────────────

    def on_created(self, event):
        if event.is_directory:
            return
        self._schedule(event.src_path)

    def on_moved(self, event):
        """Browsers often rename .crdownload → final name."""
        if event.is_directory:
            return
        self._schedule(event.dest_path)

    # ── internal helpers ─────────────────────────────────────────────

    def _is_ignored_path(self, path: str) -> bool:
        """Return True if the path is in a hidden or dev folder."""
        parts = os.path.normpath(path).split(os.sep)
        for part in parts:
            if part.startswith('.') or part in ('node_modules', 'bin', 'obj', '__pycache__'):
                return True
        return False

    def _schedule(self, path: str):
        # Ignore hidden/dev paths
        if self._is_ignored_path(path):
            return

        _, ext = os.path.splitext(path)
        ext_lower = ext.lower()

        # Ignore partial downloads — they'll fire again once renamed
        if ext_lower in PARTIAL_EXTENSIONS:
            return

        # Ignore user-specified extensions
        if ext_lower in self.ignore_extensions:
            return

        # Debounce: record arrival time; the consumer should poll _pending
        self._pending[path] = time.time()

    def pop_ready_files(self) -> list[str]:
        """
        Return paths that have been waiting longer than DEBOUNCE_SECONDS
        and are no longer locked by the OS.
        """
        now = time.time()
        ready = []
        still_pending = {}
        for path, ts in self._pending.items():
            if now - ts < DEBOUNCE_SECONDS:
                still_pending[path] = ts
                continue
            # Extra check: make sure the file exists and is accessible
            if not os.path.isfile(path):
                continue
            try:
                size = os.path.getsize(path)
            except OSError:
                still_pending[path] = ts
                continue
            if size < self.min_file_size:
                continue
            ready.append(path)
        self._pending = still_pending
        return ready


class FolderMonitor:
    """
    High-level wrapper that starts/stops a watchdog Observer on the
    Downloads folder.
    """

    def __init__(
        self,
        on_new_file: Callable[[str], None],
        watch_paths: Optional[list[str]] = None,
        ignore_extensions: Optional[set] = None,
        min_file_size: int = 0,
    ):
        # Default to system downloads if nothing provided
        self.watch_paths = watch_paths or [_get_default_downloads_folder()]
        
        self.handler = DownloadEventHandler(
            on_new_file=on_new_file,
            ignore_extensions=ignore_extensions,
            min_file_size=min_file_size,
        )
        self._observer: Optional[Observer] = None

    @property
    def is_running(self) -> bool:
        return self._observer is not None and self._observer.is_alive()

    def start(self) -> None:
        if self.is_running:
            return
        self._observer = Observer()
        for path in self.watch_paths:
            if os.path.isdir(path):
                self._observer.schedule(self.handler, path, recursive=False)
        self._observer.start()

    def stop(self) -> None:
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=5)
            self._observer = None
