"""Offline session primitives; not exposed to HTTP clients yet."""
import hashlib
import secrets
import time
from contextlib import closing
from accounts import connect_accounts

SESSION_SECONDS = 8 * 60 * 60

def connect_sessions(path):
    db = connect_accounts(path)
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("CREATE TABLE IF NOT EXISTS sessions (digest TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, expires_at INTEGER NOT NULL)")
    return db

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def create_session(path, account_id):
    token = secrets.token_urlsafe(32)
    with closing(connect_sessions(path)) as db, db:
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (int(time.time()),))
        db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (digest(token), account_id, int(time.time()) + SESSION_SECONDS))
    return token

def session_account(path, token):
    if not isinstance(token, str) or len(token) != 43:
        return None
    with closing(connect_sessions(path)) as db:
        row = db.execute("SELECT sessions.account_id FROM sessions JOIN accounts ON accounts.id = sessions.account_id WHERE digest = ? AND expires_at > ?", (digest(token), int(time.time()))).fetchone()
    return row[0] if row else None

def revoke_session(path, token):
    with closing(connect_sessions(path)) as db, db:
        db.execute("DELETE FROM sessions WHERE digest = ?", (digest(token),))
