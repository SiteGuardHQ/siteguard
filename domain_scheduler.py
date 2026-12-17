"""Broker scheduler; requires an explicitly supplied isolated collector."""
import fcntl
import os
from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone, timedelta
from customer_sites import connect_sites
from pilot_policy import ensure_approvals, approved
from domain_monitor import ensure_tables, save_observation

def run_batch(path, collector, now=None):
    if os.getenv("SITEGUARD_DOMAIN_WORKER") != "1":
        return 0
    if not callable(collector):
        raise ValueError("Isolated collector required")
    now = now or datetime.now(timezone.utc)
    cutoff = (now-timedelta(days=1)).isoformat()
    fd = os.open(str(Path(path).resolve())+".domain.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        with closing(connect_sites(path)) as db, db:
            ensure_tables(db)
            ensure_approvals(db)
            row = db.execute("""SELECT s.id,s.account_id,s.url,d.domain
                FROM customer_domains d JOIN customer_sites s ON s.id=d.site_id
                JOIN pilot_approvals p ON p.account_id=s.account_id AND p.url=s.url
                WHERE d.checked_at IS NULL OR d.checked_at<=?
                ORDER BY COALESCE(d.checked_at,''),s.id LIMIT 1""",(cutoff,)).fetchone()
        if not row:
            return 0
        site,account,url,domain = row
        with closing(connect_sites(path)) as db:
            if not approved(db,account,url) or not db.execute("""SELECT 1 FROM customer_domains d
                JOIN customer_sites s ON s.id=d.site_id WHERE s.id=? AND s.account_id=? AND s.url=? AND d.domain=?""",
                (site,account,url,domain)).fetchone():
                return 0
        try:
            record = collector(domain)
        except Exception:
            record = None
        save_observation(path,account,site,domain,record,now)
        from domain_manual import process_reminder
        process_reminder(path,account,site,now)
        return 1
    finally:
        os.close(fd)
