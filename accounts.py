"""Offline account storage foundation; not exposed through the API."""
import hashlib
import hmac
import secrets
import sqlite3
from contextlib import closing

ITERATIONS = 600_000

def hash_password(password):
    if not 12 <= len(password) <= 256:
        raise ValueError("Password must contain 12 to 256 characters")
    salt = secrets.token_bytes(32)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"

def verify_password(password, encoded):
    if not 12 <= len(password) <= 256:
        return False
    try:
        algorithm, rounds, salt, expected = encoded.split("$")
        if algorithm != "pbkdf2_sha256" or int(rounds) != ITERATIONS:
            return False
        salt_bytes = bytes.fromhex(salt)
        expected_bytes = bytes.fromhex(expected)
        if len(salt_bytes) != 32 or len(expected_bytes) != 32:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt_bytes, ITERATIONS)
        return hmac.compare_digest(actual, expected_bytes)
    except (ValueError, TypeError, AttributeError):
        return False

def connect_accounts(path):
    db = sqlite3.connect(path, timeout=10)
    db.execute("CREATE TABLE IF NOT EXISTS accounts (id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL)")
    return db

def create_account(path, email, password):
    email = email.strip().casefold()
    if len(email) > 254 or email.count("@") != 1 or any(c.isspace() for c in email) or not all(email.split("@")):
        raise ValueError("Invalid email")
    account_id = secrets.token_hex(16)
    encoded = hash_password(password)
    with closing(connect_accounts(path)) as db, db:
        db.execute("INSERT INTO accounts VALUES (?, ?, ?)", (account_id, email, encoded))
    return account_id

def authenticate(path, email, password):
    with closing(connect_accounts(path)) as db:
        row = db.execute("SELECT id, password_hash FROM accounts WHERE email = ?", (email.strip().casefold(),)).fetchone()
    if row and verify_password(password, row[1]):
        return row[0]
    return None
