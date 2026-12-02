"""Account-scoped snapshot storage. Internal only; no public routes."""
import json
import sqlite3
from contextlib import closing
from accounts import connect_accounts
from sessions import session_account

def connect_workspace(path):
    db = connect_accounts(path)
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("CREATE TABLE IF NOT EXISTS workspace_snapshots (id INTEGER PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, payload TEXT NOT NULL)")
    db.execute("CREATE INDEX IF NOT EXISTS workspace_snapshot_owner ON workspace_snapshots(account_id, id)")
    return db

def save_workspace_snapshot(path, account_id, report):
    """Trusted internal writer; never accept account_id from an untrusted request."""
    with closing(connect_workspace(path)) as db, db:
        db.execute("INSERT INTO workspace_snapshots(account_id,payload) VALUES (?,?)", (account_id, json.dumps(report)))

def read_workspace_history(path, token, limit=100):
    account_id = session_account(path, token)
    if account_id is None:
        raise PermissionError("Invalid session")
    if not isinstance(limit, int) or not 1 <= limit <= 500:
        raise ValueError("Invalid limit")
    with closing(connect_workspace(path)) as db:
        rows = db.execute("SELECT payload FROM workspace_snapshots WHERE account_id = ? ORDER BY id DESC LIMIT ?", (account_id, limit)).fetchall()
        return [json.loads(row[0]) for row in rows]
