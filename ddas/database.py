"""
database.py — DDAS Database Management Module

Manages a local SQLite database that stores metadata of all previously
identified datasets (file hash, name, size, path, timestamp, source).
"""

import sqlite3
import os
from datetime import datetime
from typing import Optional


DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ddas_registry.db")


def get_connection(db_path: str = DB_FILE) -> sqlite3.Connection:
    """Return a connection to the SQLite database, creating it if needed."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database(db_path: str = DB_FILE) -> None:
    """Create the dataset_registry table if it doesn't already exist."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS dataset_registry (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_hash TEXT UNIQUE NOT NULL,
            file_name TEXT NOT NULL,
            file_size_mb REAL,
            local_path TEXT NOT NULL,
            download_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            source_url TEXT
        )
    """)
    # Table for user-defined ignore extensions
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ignore_list (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            extension TEXT UNIQUE NOT NULL
        )
    """)
    # Table for excluded folders
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS excluded_folders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            folder_path TEXT UNIQUE NOT NULL
        )
    """)
    # Table for general persistent settings
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS system_config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    # Table for multiple monitored folders (Include List)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS monitored_folders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            folder_path TEXT UNIQUE NOT NULL
        )
    """)
    # Table for queued duplicate detections
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS detection_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            new_file_path TEXT NOT NULL,
            existing_file_hash TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # ── Migration ──
    # Check if we have an old 'monitored_path' setting and move it to the new table
    cursor.execute("SELECT value FROM system_config WHERE key = 'monitored_path'")
    row = cursor.fetchone()
    if row:
        old_path = row["value"]
        try:
            cursor.execute("INSERT INTO monitored_folders (folder_path) VALUES (?)", (old_path,))
        except sqlite3.IntegrityError:
            pass
        cursor.execute("DELETE FROM system_config WHERE key = 'monitored_path'")
    
    conn.commit()
    conn.close()


def lookup_hash(file_hash: str, db_path: str = DB_FILE) -> Optional[dict]:
    """
    Check if a file hash already exists in the registry.
    Returns the matching row as a dict, or None.
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM dataset_registry WHERE file_hash = ?", (file_hash,)
    )
    row = cursor.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def insert_record(
    file_hash: str,
    file_name: str,
    file_size_mb: float,
    local_path: str,
    source_url: str = "",
    db_path: str = DB_FILE,
) -> bool:
    """
    Insert a new record into the dataset_registry.
    Returns True on success, False if the hash already exists.
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO dataset_registry (file_hash, file_name, file_size_mb, local_path, source_url)
            VALUES (?, ?, ?, ?, ?)
            """,
            (file_hash, file_name, file_size_mb, local_path, source_url),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def get_all_records(db_path: str = DB_FILE) -> list[dict]:
    """Return all records in the registry."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM dataset_registry ORDER BY download_timestamp DESC")
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def get_stats(db_path: str = DB_FILE) -> dict:
    """Return aggregate statistics for the dashboard."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*), SUM(file_size_mb) FROM dataset_registry")
    count, total_size = cursor.fetchone()
    conn.close()
    return {
        "total_files": count or 0,
        "total_size_mb": total_size or 0.0
    }

# ── Queue helpers ────────────────────────────────────────────────────

def add_to_queue(new_file_path: str, existing_file_hash: str, db_path: str = DB_FILE) -> int:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO detection_queue (new_file_path, existing_file_hash) VALUES (?, ?)",
        (new_file_path, existing_file_hash)
    )
    last_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return last_id

def get_pending_queue(db_path: str = DB_FILE) -> list[dict]:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM detection_queue WHERE status = 'pending' ORDER BY timestamp DESC")
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows

def resolve_queue_item(item_id: int, status: str, db_path: str = DB_FILE) -> None:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("UPDATE detection_queue SET status = ? WHERE id = ?", (status, item_id))
    conn.commit()
    conn.close()


# ── Ignore-list helpers ──────────────────────────────────────────────

def get_ignore_extensions(db_path: str = DB_FILE) -> list[str]:
    """Return all extensions in the ignore list."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT extension FROM ignore_list")
    result = [r["extension"] for r in cursor.fetchall()]
    conn.close()
    return result


def add_ignore_extension(ext: str, db_path: str = DB_FILE) -> bool:
    """Add an extension to the ignore list. Returns True on success."""
    if not ext.startswith("."):
        ext = "." + ext
    conn = get_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO ignore_list (extension) VALUES (?)", (ext,))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def remove_ignore_extension(ext: str, db_path: str = DB_FILE) -> None:
    """Remove an extension from the ignore list."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM ignore_list WHERE extension = ?", (ext,))
    conn.commit()
    conn.close()


# ── Excluded-folder helpers ──────────────────────────────────────────

def get_excluded_folders(db_path: str = DB_FILE) -> list[str]:
    """Return all excluded folder paths."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT folder_path FROM excluded_folders")
    result = [r["folder_path"] for r in cursor.fetchall()]
    conn.close()
    return result


def add_excluded_folder(folder: str, db_path: str = DB_FILE) -> bool:
    """Add a folder to the exclusion list."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO excluded_folders (folder_path) VALUES (?)", (folder,))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def remove_excluded_folder(folder: str, db_path: str = DB_FILE) -> None:
    """Remove a folder from the exclusion list."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM excluded_folders WHERE folder_path = ?", (folder,))
    conn.commit()
    conn.close()


# ── Monitored-folder (Include List) helpers ──────────────────────────

def get_monitored_folders(db_path: str = DB_FILE) -> list[str]:
    """Return all folders in the monitored (include) list."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT folder_path FROM monitored_folders")
    result = [r["folder_path"] for r in cursor.fetchall()]
    conn.close()
    return result


def add_monitored_folder(folder: str, db_path: str = DB_FILE) -> bool:
    """Add a folder to the monitored list."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO monitored_folders (folder_path) VALUES (?)", (folder,))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def remove_monitored_folder(folder: str, db_path: str = DB_FILE) -> None:
    """Remove a folder from the monitored list."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM monitored_folders WHERE folder_path = ?", (folder,))
    conn.commit()
    conn.close()



# ── Config / Settings helpers ────────────────────────────────────────

def get_config(key: str, default: Optional[str] = None, db_path: str = DB_FILE) -> Optional[str]:
    """Retrieve a configuration value from the database."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM system_config WHERE key = ?", (key,))
    row = cursor.fetchone()
    conn.close()
    return row["value"] if row else default


def set_config(key: str, value: str, db_path: str = DB_FILE) -> None:
    """Store or update a configuration value."""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO system_config (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value)
    )
    conn.commit()
    conn.close()

