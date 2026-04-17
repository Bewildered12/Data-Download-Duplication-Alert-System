"""
hasher.py — DDAS SHA-256 Hashing Engine

Provides a buffered, progress-reporting SHA-256 hasher suitable for
multi-gigabyte files.  Runs in a QThread so the UI stays responsive.
"""

import hashlib
import os
import sys

from PyQt6.QtCore import QThread, pyqtSignal

# 64 KB read buffer — optimal for modern SSDs
BUFFER_SIZE = 65_536

# Minimum file size (in bytes) to trigger duplicate checking.
# Set to 0 to check all files regardless of size.
MIN_FILE_SIZE = 0


def generate_sha256(file_path: str, buffer_size: int = BUFFER_SIZE) -> str:
    """
    Compute the SHA-256 hash of *file_path* using buffered reads.
    Returns the hex-digest string.
    """
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(buffer_size)
            if not chunk:
                break
            sha.update(chunk)
    return sha.hexdigest()


class HashWorker(QThread):
    """
    QThread that hashes a file in the background and emits progress.

    Signals
    -------
    progress(int)   : percentage complete (0-100)
    finished(str, str) : (file_path, hex_digest) when done
    error(str)      : error message if something fails
    """

    progress = pyqtSignal(int)
    finished = pyqtSignal(str, str)
    error = pyqtSignal(str)

    def __init__(self, file_path: str, parent=None):
        super().__init__(parent)
        self.file_path = file_path

    def run(self):
        try:
            # Lower process priority on Windows to avoid slowing the PC
            if sys.platform == "win32":
                try:
                    import psutil
                    p = psutil.Process(os.getpid())
                    p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
                except ImportError:
                    pass

            total = os.path.getsize(self.file_path)
            sha = hashlib.sha256()
            processed = 0

            with open(self.file_path, "rb") as f:
                while True:
                    chunk = f.read(BUFFER_SIZE)
                    if not chunk:
                        break
                    sha.update(chunk)
                    processed += len(chunk)
                    if total > 0:
                        self.progress.emit(int(processed / total * 100))

            self.finished.emit(self.file_path, sha.hexdigest())
        except Exception as exc:
            self.error.emit(f"Hashing failed for {self.file_path}: {exc}")
