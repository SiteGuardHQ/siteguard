"""Offline scheduling foundation. No executable entry point or network fallback."""
import os
import fcntl
import time
from pathlib import Path
from contextlib import closing
from customer_audits import connect_history, save_audit, clean_result
from pilot_policy import approved

INTERVAL = 7 * 86400
RETRY_INTERVAL = 86400

def run_one(path, collector):
    """Trusted operator supplies a separately isolated, bounded collector."""
    path = Path(path).resolve()
    lock = os.open(str(path)+".audit.lock", os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        with closing(connect_history(path)) as db:
            row = db.execute("""SELECT s.id,s.account_id,s.url
                FROM customer_sites s JOIN pilot_approvals p
                ON p.account_id=s.account_id AND p.url=s.url
                LEFT JOIN customer_audits a ON a.id=(
                    SELECT id FROM customer_audits WHERE site_id=s.id
                    ORDER BY id DESC LIMIT 1)
                WHERE s.url LIKE 'https://%' AND (
                    a.id IS NULL OR
                    CAST(strftime('%s',a.checked_at) AS INTEGER) <= ? -
                    CASE WHEN json_valid(a.payload) THEN
                        CASE WHEN json_extract(a.payload,'$.state')='unavailable'
                             THEN ? ELSE ? END
                    ELSE ? END)
                ORDER BY COALESCE(a.checked_at,''),s.id LIMIT 1""",
                (int(time.time()), RETRY_INTERVAL, INTERVAL, INTERVAL)).fetchone()
            if row is None:
                return False
            site, account, url = row
            if not approved(db,account,url):
                return False
        try:
            result = clean_result(collector(url))
        except Exception:
            result = {"state":"unavailable"}
        return save_audit(path,account,site,url,result)
    finally:
        os.close(lock)
