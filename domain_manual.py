"""Manual renewal dates are operator supplied, never registry verified."""
from contextlib import closing
from datetime import date
from customer_sites import connect_sites
from pilot_policy import approved
from domain_monitor import ensure_tables

def ensure_manual_tables(db):
    db.execute("""CREATE TABLE IF NOT EXISTS customer_domain_manual (
        site_id TEXT PRIMARY KEY REFERENCES customer_sites(id) ON DELETE CASCADE,
        domain TEXT NOT NULL, renewal_date TEXT NOT NULL)""")

def set_renewal_date(path, account, site, renewal_date):
    """Operator must independently confirm the registrar date; None clears it."""
    if renewal_date is not None:
        if not isinstance(renewal_date,str) or date.fromisoformat(renewal_date).isoformat()!=renewal_date:
            raise ValueError("Expected YYYY-MM-DD")
    with closing(connect_sites(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_tables(db)
        ensure_manual_tables(db)
        row = db.execute("""SELECT s.url,d.domain FROM customer_sites s
            JOIN customer_domains d ON d.site_id=s.id
            WHERE s.id=? AND s.account_id=?""",(site,account)).fetchone()
        if not row or not approved(db,account,row[0]):
            raise PermissionError("Unapproved site")
        previous = db.execute("SELECT domain,renewal_date FROM customer_domain_manual WHERE site_id=?", (site,)).fetchone()
        if previous and previous != (row[1], renewal_date):
            from customer_email import ensure_email_tables
            ensure_email_tables(db)
            db.execute("UPDATE customer_email_outbox SET state='cancelled' WHERE site_id=? AND account_id=? AND kind='domain_manual_renewal' AND state='pending'", (site,account))
        if renewal_date is None:
            db.execute("DELETE FROM customer_domain_manual WHERE site_id=?",(site,))
        else:
            db.execute("""INSERT INTO customer_domain_manual VALUES (?,?,?)
                ON CONFLICT(site_id) DO UPDATE SET domain=excluded.domain,
                renewal_date=excluded.renewal_date""",(site,row[1],renewal_date))


def process_reminder(path, account, site, now=None):
    """Send only the most urgent applicable threshold; never backfill old alerts."""
    from datetime import datetime, timezone
    from customer_alerts import ensure_alert_tables
    from customer_email import enqueue_alert
    now = now or datetime.now(timezone.utc)
    with closing(connect_sites(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_tables(db)
        ensure_manual_tables(db)
        row = db.execute("""SELECT s.url,m.domain,m.renewal_date,d.state
            FROM customer_domain_manual m JOIN customer_domains d
            ON d.site_id=m.site_id AND d.domain=m.domain
            JOIN customer_sites s ON s.id=m.site_id
            WHERE s.id=? AND s.account_id=?""",(site,account)).fetchone()
        if not row or not approved(db,account,row[0]) or row[3]!="unavailable":
            return False
        days = (date.fromisoformat(row[2])-now.date()).days
        threshold = next((n for n in (0,1,7,14,30) if days<=n),None)
        if threshold is None:
            return False
        db.execute("""CREATE TABLE IF NOT EXISTS customer_domain_manual_reminders (
            site_id TEXT REFERENCES customer_sites(id) ON DELETE CASCADE,
            domain TEXT, renewal_date TEXT, threshold INTEGER,
            PRIMARY KEY(site_id,domain,renewal_date,threshold))""")
        inserted = db.execute("""INSERT OR IGNORE INTO customer_domain_manual_reminders
            VALUES (?,?,?,?)""",(site,row[1],row[2],threshold)).rowcount
        if not inserted:
            return False
        ensure_alert_tables(db)
        db.execute("INSERT INTO customer_alerts(site_id,kind,created_at) VALUES (?,?,?)",
                   (site,"domain_manual_renewal",now.isoformat()))
        enqueue_alert(db,site,account,"domain_manual_renewal",int(now.timestamp()))
        return True
