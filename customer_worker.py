"""Experimental bounded single-worker batch. Requires deployed egress isolation."""
import os
import json
import time
import fcntl
from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing
from customer_sites import connect_sites
from workspaces import connect_workspace
from isolated_checker import check_via_socket, sanitize, failure
from customer_alerts import record_alerts
from pilot_policy import ensure_approvals, approved

CHECK_INTERVAL = 900
MAX_BATCH = 5
BATCH_BUDGET = 40
HISTORY_LIMIT = 500

def run_batch(path, checker=check_via_socket, limit=MAX_BATCH, require_approval=True):
    if type(limit) is not int or not 1 <= limit <= MAX_BATCH:
        raise ValueError("Invalid batch limit")
    # Keep this file in the trusted database directory. Never unlink it
    # while workers may be active. All broker processes must share this lock.
    path = Path(path).resolve()
    lock = os.open(str(path) + ".worker.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        return _run_locked(path, checker, limit, require_approval)
    finally:
        os.close(lock)

def _run_locked(path, checker, limit, require_approval):
    deadline = time.monotonic() + BATCH_BUDGET
    with closing(connect_sites(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS customer_schedule (site_id TEXT PRIMARY KEY REFERENCES customer_sites(id) ON DELETE CASCADE, last_checked INTEGER NOT NULL)")
        ensure_approvals(db)
        rows = db.execute("""WITH due AS (
            SELECT s.id,s.account_id,s.url,COALESCE(c.last_checked,0) AS last_checked,
                   ROW_NUMBER() OVER (PARTITION BY s.account_id ORDER BY COALESCE(c.last_checked,0),s.id) AS turn
            FROM customer_sites s LEFT JOIN customer_schedule c ON c.site_id=s.id
            WHERE (c.last_checked IS NULL OR c.last_checked <= ?)
              AND (? = 0 OR EXISTS (SELECT 1 FROM pilot_approvals p WHERE p.account_id=s.account_id AND p.url=s.url))
        ) SELECT id,account_id,url FROM due
          ORDER BY turn,last_checked,id LIMIT ?""", (int(time.time())-CHECK_INTERVAL,int(require_approval),limit)).fetchall()
    attempted = 0
    for site_id, account, url in rows:
        # Soft budget: never begin another check after the deadline.
        # The isolated checker and eventual systemd service have separate hard limits.
        if time.monotonic() >= deadline:
            break
        with closing(connect_sites(path)) as db:
            if not db.execute("SELECT 1 FROM customer_sites WHERE id=? AND account_id=? AND url=?", (site_id,account,url)).fetchone():
                continue
            if require_approval and not approved(db, account, url):
                continue
        if time.monotonic() >= deadline:
            break
        attempted += 1
        try:
            result = sanitize(checker(url))
        except Exception:
            result = failure()
        report = {"checked_at": datetime.now(timezone.utc).isoformat(), "results": [{"site_id": site_id, "url": url, **result}]}
        with closing(connect_workspace(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM customer_sites WHERE id=? AND account_id=? AND url=?", (site_id,account,url)).fetchone():
                continue
            if require_approval and not approved(db, account, url):
                continue
            db.execute("INSERT INTO workspace_snapshots(account_id,payload) VALUES (?,?)", (account,json.dumps(report)))
            record_alerts(db, site_id, account, result, report["checked_at"])
            db.execute("INSERT INTO customer_schedule VALUES (?,?) ON CONFLICT(site_id) DO UPDATE SET last_checked=excluded.last_checked", (site_id,int(time.time())))
            db.execute("DELETE FROM workspace_snapshots WHERE account_id=? AND id NOT IN (SELECT id FROM workspace_snapshots WHERE account_id=? ORDER BY id DESC LIMIT ?)", (account,account,HISTORY_LIMIT))
    return attempted

if __name__ == "__main__":
    if os.getenv("SITEGUARD_CUSTOMER_WORKER") != "1":
        raise SystemExit("Experimental worker disabled")
    if os.getenv("SITEGUARD_ISOLATED_CHECKER") != "1":
        raise SystemExit("Isolated checker not configured")
    if os.getenv("SITEGUARD_PRIVATE_PILOT") != "1":
        raise SystemExit("Private pilot mode required")
    run_batch(os.environ["SITEGUARD_ACCOUNTS_DB"])
