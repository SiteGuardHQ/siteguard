import hashlib
import time
from contextlib import closing
from accounts import connect_accounts

def allow_attempt(path, action, email, now=None):
    now = int(time.time()) if now is None else int(now)
    window = now // 900
    key = hashlib.sha256(email.strip().casefold().encode()).hexdigest()
    limits = [(action + ":global", 60 if action == "login" else 15),
              (action + ":" + key, 5 if action == "login" else 3)]
    with closing(connect_accounts(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS auth_limits (key TEXT PRIMARY KEY, window INTEGER NOT NULL, attempts INTEGER NOT NULL)")
        db.execute("DELETE FROM auth_limits WHERE window < ?", (window,))
        for name, maximum in limits:
            row = db.execute("SELECT attempts FROM auth_limits WHERE key=? AND window=?", (name, window)).fetchone()
            if row and row[0] >= maximum:
                return False
        for name, _ in limits:
            db.execute("INSERT INTO auth_limits VALUES (?, ?, 1) ON CONFLICT(key) DO UPDATE SET attempts=attempts+1", (name, window))
        return True
