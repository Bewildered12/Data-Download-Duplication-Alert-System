"""
crawler.py — DDAS Initial Folder Crawler

Walks a directory tree and hashes every file that exceeds the size
threshold, populating the database with an initial inventory of
known datasets.
"""

import os
import sys

from .database import initialize_database, insert_record, get_excluded_folders, get_ignore_extensions
from .hasher import generate_sha256, MIN_FILE_SIZE


def crawl_folder(
    root_folder: str,
    min_size: int = MIN_FILE_SIZE,
    verbose: bool = True,
) -> dict:
    """
    Recursively walk *root_folder*, hash qualifying files, and insert
    them into the database.

    Returns a summary dict with counts of files scanned, inserted, and
    already-known (duplicates).
    """
    initialize_database()
    ignored_exts = set(get_ignore_extensions())
    excluded = set(os.path.normpath(p) for p in get_excluded_folders())

    stats = {"scanned": 0, "inserted": 0, "duplicates": 0, "errors": 0}

    for dirpath, dirnames, filenames in os.walk(root_folder):
        # Filter out hidden directories and dev folders from dirnames to skip them entirely
        dirnames[:] = [d for d in dirnames if not d.startswith('.') and d not in ('node_modules', 'bin', 'obj', '__pycache__')]

        # Skip already-excluded folders (from database)
        norm_dir = os.path.normpath(dirpath)
        if any(norm_dir.startswith(ex) for ex in excluded):
            continue

        for fname in filenames:
            fpath = os.path.join(dirpath, fname)

            # Skip by extension
            _, ext = os.path.splitext(fname)
            if ext.lower() in ignored_exts:
                continue

            # Skip small files
            try:
                size = os.path.getsize(fpath)
            except OSError:
                stats["errors"] += 1
                continue

            if size < min_size:
                continue

            stats["scanned"] += 1
            if verbose:
                print(f"  Hashing: {fpath}  ({size / (1024*1024):.1f} MB)")

            try:
                file_hash = generate_sha256(fpath)
                inserted = insert_record(
                    file_hash=file_hash,
                    file_name=fname,
                    file_size_mb=round(size / (1024 * 1024), 2),
                    local_path=fpath,
                )
                if inserted:
                    stats["inserted"] += 1
                else:
                    stats["duplicates"] += 1
            except Exception as exc:
                if verbose:
                    print(f"  ERROR: {exc}")
                stats["errors"] += 1

    return stats


# ── CLI entry-point ──────────────────────────────────────────────────
if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Downloads")
    print(f"Crawling: {folder}")
    print(f"Min size: {MIN_FILE_SIZE / (1024*1024):.0f} MB")
    result = crawl_folder(folder, verbose=True)
    print(f"\nDone — Scanned: {result['scanned']}, "
          f"New: {result['inserted']}, "
          f"Duplicates: {result['duplicates']}, "
          f"Errors: {result['errors']}")
