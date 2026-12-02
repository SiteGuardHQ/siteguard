"""SQLite storage for monitoring snapshots."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE IF NOT EXISTS snapshots (id INTEGER PRIMARY KEY, checked_at TEXT NOT NULL, payload TEXT NOT NULL)")
    return db

def save_snapshot(path, report):
    with closing(connect(path)) as db, db:
        db.execute("INSERT INTO snapshots (checked_at, payload) VALUES (?, ?)", (report["checked_at"], json.dumps(report)))

def snapshots(path, limit=100):
    with closing(connect(path)) as db:
        rows = db.execute("SELECT payload FROM snapshots ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [json.loads(row["payload"]) for row in rows]
