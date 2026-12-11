"""Metadata-only audit log; no questions, code, results or credentials persisted."""
import os
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path

DB_PATH = Path(os.getenv('AUDIT_DB_PATH', 'runtime/audit.db'))

def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH, timeout=5) as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS events (timestamp TEXT, status TEXT)')

def log_query(user_query, generated_code, status, result):
    # Preserve the original call signature without recording content.
    try:
        init_db()
        with sqlite3.connect(DB_PATH, timeout=5) as conn:
            conn.execute('INSERT INTO events VALUES (?, ?)', (datetime.now(timezone.utc).isoformat(), status))
            conn.execute("DELETE FROM events WHERE timestamp < ?", ((datetime.now(timezone.utc).replace(microsecond=0) - timedelta(days=7)).isoformat(),))
    except (sqlite3.Error, OSError):
        import logging
        logging.getLogger(__name__).warning('Audit write unavailable')
