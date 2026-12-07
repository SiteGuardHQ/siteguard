"""Experimental single-worker batch. Do not enable without egress isolation."""
import os
import json
import time
from datetime import datetime, timezone
from contextlib import closing
from customer_sites import connect_sites
from workspaces import connect_workspace
from isolated_checker import check_via_socket, sanitize, failure

def run_batch(path, checker=check_via_socket, limit=20):
    if not 1 <= limit <= 20:
        raise ValueError("Invalid batch limit")
    with closing(connect_sites(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS customer_schedule (site_id TEXT PRIMARY KEY REFERENCES customer_sites(id) ON DELETE CASCADE, last_checked INTEGER NOT NULL)")
        rows = db.execute("""SELECT s.id,s.account_id,s.url FROM customer_sites s
            LEFT JOIN customer_schedule c ON c.site_id=s.id
            WHERE c.last_checked IS NULL OR c.last_checked <= ?
            ORDER BY COALESCE(c.last_checked,0),s.id LIMIT ?""", (int(time.time())-900,limit)).fetchall()
    for site_id, account, url in rows:
        try:
            result = sanitize(checker(url))
        except Exception:
            result = failure()
        report = {"checked_at": datetime.now(timezone.utc).isoformat(), "results": [{"site_id": site_id, "url": url, **result}]}
        with closing(connect_workspace(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM customer_sites WHERE id=? AND account_id=?", (site_id,account)).fetchone():
                continue
            db.execute("INSERT INTO workspace_snapshots(account_id,payload) VALUES (?,?)", (account,json.dumps(report)))
            db.execute("INSERT INTO customer_schedule VALUES (?,?) ON CONFLICT(site_id) DO UPDATE SET last_checked=excluded.last_checked", (site_id,int(time.time())))
            db.execute("DELETE FROM workspace_snapshots WHERE account_id=? AND id NOT IN (SELECT id FROM workspace_snapshots WHERE account_id=? ORDER BY id DESC LIMIT 500)", (account,account))
    return len(rows)

if __name__ == "__main__":
    if os.getenv("SITEGUARD_CUSTOMER_WORKER") != "1":
        raise SystemExit("Experimental worker disabled")
    if os.getenv("SITEGUARD_ISOLATED_CHECKER") != "1":
        raise SystemExit("Isolated checker not configured")
    run_batch(os.environ["SITEGUARD_ACCOUNTS_DB"])
