"""Operator-only exact URL approvals for the initial private pilot."""
from contextlib import closing
from customer_sites import connect_sites, normalize_url

MAX_ACCOUNTS = 5
MAX_TARGETS = 25
MAX_PER_ACCOUNT = 5

def ensure_approvals(db):
    db.execute("""CREATE TABLE IF NOT EXISTS pilot_approvals (
        account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
        url TEXT NOT NULL,
        PRIMARY KEY(account_id,url)
    )""")

def approved(db, account_id, url):
    ensure_approvals(db)
    return db.execute("SELECT 1 FROM pilot_approvals WHERE account_id=? AND url=?", (account_id,url)).fetchone() is not None

def approve_target(path, account_id, url):
    """Trusted operator only; confirm authorization before calling."""
    url = normalize_url(url)
    if "?" in url:
        raise ValueError("Query strings are not allowed in the pilot")
    with closing(connect_sites(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_approvals(db)
        if not db.execute("SELECT 1 FROM accounts WHERE id=?", (account_id,)).fetchone():
            raise ValueError("Unknown account")
        if approved(db,account_id,url):
            return url
        count = db.execute("SELECT COUNT(*) FROM pilot_approvals WHERE account_id=?", (account_id,)).fetchone()[0]
        if count >= MAX_PER_ACCOUNT:
            raise ValueError("Account approval limit reached")
        if db.execute("SELECT COUNT(*) FROM pilot_approvals").fetchone()[0] >= MAX_TARGETS:
            raise ValueError("Pilot target limit reached")
        if count == 0 and db.execute("SELECT COUNT(DISTINCT account_id) FROM pilot_approvals").fetchone()[0] >= MAX_ACCOUNTS:
            raise ValueError("Pilot account limit reached")
        db.execute("INSERT INTO pilot_approvals VALUES (?,?)", (account_id,url))
    return url

def revoke_target(path, account_id, url):
    url = normalize_url(url)
    with closing(connect_sites(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_approvals(db)
        removed = db.execute("DELETE FROM pilot_approvals WHERE account_id=? AND url=?", (account_id,url)).rowcount == 1
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='customer_email_outbox'").fetchone():
            db.execute("""UPDATE customer_email_outbox SET state='cancelled'
                WHERE account_id=? AND state='pending' AND site_id IN
                (SELECT id FROM customer_sites WHERE account_id=? AND url=?)""",
                (account_id,account_id,url))
        return removed
