"""Separate installed program assets from writable user data."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FROZEN = bool(getattr(sys, 'frozen', False))


def data_directory():
    if FROZEN:
        return Path(os.environ['LOCALAPPDATA']) / 'Ajde' / 'data'
    return ROOT / 'instance'


def environment_file():
    return data_directory() / '.env' if FROZEN else ROOT / '.env'


def backup_before_upgrade(folder):
    if not FROZEN:
        return
    from version import APP_VERSION
    import sqlite3
    from contextlib import closing
    from datetime import datetime, timezone
    marker=folder/'app-version.txt'
    previous=marker.read_text(encoding='utf-8').strip() if marker.exists() else 'unknown'
    database=folder/'learning.sqlite3'
    if database.exists() and previous!=APP_VERSION:
        backups=folder/'backups';backups.mkdir(exist_ok=True)
        stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')
        with closing(sqlite3.connect(database)) as source, closing(sqlite3.connect(backups/f'before-{APP_VERSION}-{stamp}.sqlite3')) as target:
            source.backup(target)


def mark_data_version(folder):
    if FROZEN:
        from version import APP_VERSION
        (folder/'app-version.txt').write_text(APP_VERSION,encoding='utf-8')
