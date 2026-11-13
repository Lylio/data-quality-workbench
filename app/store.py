"""SQLite persistence; raw uploaded files are never stored."""
import json
import os
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4


def connect():
    path = Path(os.environ.get('WORKBENCH_DB', 'data/workbench.sqlite3'))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute('CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, name TEXT NOT NULL, payload TEXT NOT NULL)')
    return db


def save(name, config, report):
    result = dict(id=uuid4().hex, created_at=datetime.now(timezone.utc).isoformat(), name=name, config=config, **report)
    with connect() as db:
        db.execute('INSERT INTO runs VALUES (?, ?, ?, ?)', (result['id'], result['created_at'], name, json.dumps(result)))
    db.close()
    return result


def history():
    with connect() as db:
        rows = db.execute('SELECT id, created_at, name FROM runs ORDER BY created_at DESC LIMIT 100').fetchall()
    db.close()
    return [dict(r) for r in rows]


def get(run_id):
    with connect() as db:
        row = db.execute('SELECT payload FROM runs WHERE id = ?', (run_id,)).fetchone()
    db.close()
    return json.loads(row['payload']) if row else None


def delete(run_id):
    with connect() as db:
        deleted = db.execute('DELETE FROM runs WHERE id = ?', (run_id,)).rowcount > 0
    db.close()
    return deleted
