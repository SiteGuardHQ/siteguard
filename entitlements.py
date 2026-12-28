"""Local operator-managed allowances, not payment or subscription status."""
from contextlib import closing
from accounts import connect_accounts

LIMITS = {"pilot": 5, "starter": 1, "professional": 5}

def ensure_entitlements(db):
    db.execute("CREATE TABLE IF NOT EXISTS account_entitlements (account_id TEXT PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE, tier TEXT NOT NULL CHECK(tier IN ('pilot','starter','professional')))")

def site_limit(db, account):
    ensure_entitlements(db)
    row = db.execute("SELECT tier FROM account_entitlements WHERE account_id=?", (account,)).fetchone()
    return LIMITS[row[0]] if row else LIMITS["pilot"]

def set_tier(path, account, tier):
    """Trusted local operator only; never expose as a customer mutation."""
    if tier not in LIMITS:
        raise ValueError("Unsupported tier")
    from customer_sites import connect_sites
    with closing(connect_sites(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_entitlements(db)
        if not db.execute("SELECT 1 FROM accounts WHERE id=?", (account,)).fetchone():
            raise ValueError("Unknown account")
        count = db.execute("SELECT COUNT(*) FROM customer_sites WHERE account_id=?", (account,)).fetchone()[0]
        if count > LIMITS[tier]:
            raise ValueError("Remove excess websites before changing tier")
        db.execute("INSERT INTO account_entitlements(account_id,tier) VALUES (?,?) ON CONFLICT(account_id) DO UPDATE SET tier=excluded.tier", (account,tier))
