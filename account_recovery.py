"""Trusted account recovery primitives. Not exposed as public HTTP endpoints."""
import hashlib
import re
import secrets
import time
from contextlib import closing
from accounts import hash_password
from sessions import connect_sessions
from customer_email import mailbox

LIFETIMES = {"verify": 86400, "reset": 1800}

def ensure_recovery_tables(db):
    db.execute("""CREATE TABLE IF NOT EXISTS account_verified_email (
        account_id TEXT PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
        email TEXT NOT NULL,
        verified_at INTEGER NOT NULL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS account_recovery_tokens (
        digest TEXT PRIMARY KEY,
        account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
        email TEXT NOT NULL,
        purpose TEXT NOT NULL,
        expires_at INTEGER NOT NULL,
        UNIQUE(account_id,purpose)
    )""")

def token_digest(token):
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        raise ValueError("Invalid or expired token")
    return hashlib.sha256(token.encode("ascii")).hexdigest()

def issue_token(path, account_id, purpose):
    """Trusted caller only. Deliver the returned token to the bound mailbox.

    Never log, persist or return the raw token in a public response.
    Public request rate limiting and secure mail delivery are separate gates.
    """
    if purpose not in LIFETIMES:
        raise ValueError("Invalid token purpose")
    now = int(time.time())
    token = secrets.token_urlsafe(32)
    with closing(connect_sessions(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_recovery_tables(db)
        row = db.execute("SELECT email FROM accounts WHERE id=?", (account_id,)).fetchone()
        if row is None:
            raise ValueError("Unknown account")
        email = mailbox(row[0])
        if purpose == "reset" and not db.execute(
            "SELECT 1 FROM account_verified_email WHERE account_id=? AND email=?", (account_id,email)).fetchone():
            raise ValueError("Email not verified")
        db.execute("DELETE FROM account_recovery_tokens WHERE expires_at<=? OR (account_id=? AND purpose=?)",
                   (now,account_id,purpose))
        db.execute("INSERT INTO account_recovery_tokens VALUES (?,?,?,?,?)",
                   (token_digest(token),account_id,email,purpose,now+LIFETIMES[purpose]))
    return token

def _find(db, digest, purpose, now):
    row = db.execute("""SELECT t.account_id,t.email FROM account_recovery_tokens t
        JOIN accounts a ON a.id=t.account_id AND a.email=t.email
        WHERE t.digest=? AND t.purpose=? AND t.expires_at>?""",
        (digest,purpose,now)).fetchone()
    if row is None:
        raise ValueError("Invalid or expired token")
    return row

def verify_email(path, token):
    digest = token_digest(token)
    with closing(connect_sessions(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_recovery_tables(db)
        now = int(time.time())
        account_id,email = _find(db,digest,"verify",now)
        db.execute("""INSERT INTO account_verified_email VALUES (?,?,?)
            ON CONFLICT(account_id) DO UPDATE SET email=excluded.email,verified_at=excluded.verified_at""",
            (account_id,email,now))
        db.execute("DELETE FROM account_recovery_tokens WHERE digest=?", (digest,))
    return account_id

def email_verified(path, account_id):
    with closing(connect_sessions(path)) as db, db:
        ensure_recovery_tables(db)
        return db.execute("""SELECT 1 FROM account_verified_email v JOIN accounts a
            ON a.id=v.account_id AND a.email=v.email WHERE a.id=?""", (account_id,)).fetchone() is not None

def reset_password(path, token, new_password):
    digest = token_digest(token)
    # Reject invalid tokens before spending CPU on password hashing. Recheck
    # after hashing under the write lock to prevent concurrent consumption.
    with closing(connect_sessions(path)) as db, db:
        ensure_recovery_tables(db)
        _find(db,digest,"reset",int(time.time()))
    encoded = hash_password(new_password)
    with closing(connect_sessions(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_recovery_tables(db)
        account_id,email = _find(db,digest,"reset",int(time.time()))
        if not db.execute("SELECT 1 FROM account_verified_email WHERE account_id=? AND email=?",
                          (account_id,email)).fetchone():
            raise ValueError("Invalid or expired token")
        db.execute("UPDATE accounts SET password_hash=? WHERE id=?", (encoded,account_id))
        db.execute("DELETE FROM sessions WHERE account_id=?", (account_id,))
        db.execute("DELETE FROM account_recovery_tokens WHERE account_id=?", (account_id,))
    return account_id
