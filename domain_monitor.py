"""Offline broker foundation. No network access or automatic activation."""
from contextlib import closing
from datetime import datetime, timezone
from customer_sites import connect_sites
from pilot_policy import approved
from domain_expiry import domain_candidate, expiry_status

def ensure_tables(db):
    db.execute("""CREATE TABLE IF NOT EXISTS customer_domains (
        site_id TEXT PRIMARY KEY REFERENCES customer_sites(id) ON DELETE CASCADE,
        domain TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'unavailable',
        expires_at TEXT, warned_expiry TEXT, checked_at TEXT)""")

def configure_domain(path, account, site, domain):
    """Operator only: independently verify registrable domain and permission."""
    if not isinstance(domain, str) or domain != domain.lower() or domain_candidate("https://" + domain) != domain:
        raise ValueError("Invalid domain")
    with closing(connect_sites(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_tables(db)
        row = db.execute("SELECT url FROM customer_sites WHERE id=? AND account_id=?", (site,account)).fetchone()
        if not row or not approved(db,account,row[0]):
            raise PermissionError("Unapproved site")
        host = domain_candidate(row[0])
        if host != domain and not host.endswith("." + domain):
            raise ValueError("Domain does not match website")
        previous = db.execute("SELECT domain FROM customer_domains WHERE site_id=?", (site,)).fetchone()
        if previous and previous[0] != domain:
            from domain_manual import ensure_manual_tables
            from customer_email import ensure_email_tables
            ensure_manual_tables(db)
            ensure_email_tables(db)
            db.execute("DELETE FROM customer_domain_manual WHERE site_id=?", (site,))
            db.execute("UPDATE customer_email_outbox SET state='cancelled' WHERE site_id=? AND account_id=? AND kind IN ('domain_manual_renewal','domain_expiring') AND state='pending'", (site,account))
        db.execute("""INSERT INTO customer_domains(site_id,domain) VALUES (?,?)
            ON CONFLICT(site_id) DO UPDATE SET domain=excluded.domain,state='unavailable',
            expires_at=NULL,warned_expiry=NULL,checked_at=NULL WHERE domain<>excluded.domain""",(site,domain))

def save_observation(path, account, site, domain, record, now=None):
    """Trusted collector results only. Recheck approval before writing."""
    now = now or datetime.now(timezone.utc)
    result = expiry_status(domain,record,now)
    with closing(connect_sites(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_tables(db)
        row = db.execute("""SELECT s.url,d.warned_expiry FROM customer_domains d
            JOIN customer_sites s ON s.id=d.site_id
            WHERE s.id=? AND s.account_id=? AND d.domain=?""",(site,account,domain)).fetchone()
        if not row or not approved(db,account,row[0]):
            return None
        expiry = result.get("expires_at")
        if expiry:
            from customer_email import ensure_email_tables
            ensure_email_tables(db)
            db.execute("UPDATE customer_email_outbox SET state='cancelled' WHERE site_id=? AND account_id=? AND kind='domain_manual_renewal' AND state='pending'", (site,account))
        warn = result["state"] in ("warning","expired") and expiry != row[1]
        db.execute("""UPDATE customer_domains SET state=?,expires_at=?,checked_at=?,
            warned_expiry=CASE WHEN ? THEN ? ELSE warned_expiry END WHERE site_id=?""",
            (result["state"],expiry,now.isoformat(),int(warn),expiry,site))
        if warn:
            from customer_email import enqueue_alert
            from customer_alerts import ensure_alert_tables
            ensure_alert_tables(db)
            db.execute("INSERT INTO customer_alerts(site_id,kind,created_at) VALUES (?,?,?)",
                       (site,"domain_expiring",now.isoformat()))
            enqueue_alert(db,site,account,"domain_expiring")
        return result
