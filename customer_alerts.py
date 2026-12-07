"""Private customer alert storage. All writes share the broker transaction."""
from contextlib import closing
from customer_sites import connect_sites, owner
from customer_email import enqueue_alert

ALERT_LIMIT = 100

def ensure_alert_tables(db):
    db.execute("""CREATE TABLE IF NOT EXISTS customer_alert_state (
        site_id TEXT PRIMARY KEY REFERENCES customer_sites(id) ON DELETE CASCADE,
        failed_checks INTEGER NOT NULL DEFAULT 0,
        incident INTEGER NOT NULL DEFAULT 0,
        tls_state TEXT NOT NULL DEFAULT 'unknown',
        warned_expiry TEXT
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS customer_alerts (
        id INTEGER PRIMARY KEY,
        site_id TEXT NOT NULL REFERENCES customer_sites(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS customer_alert_site ON customer_alerts(site_id,id)")

def record_alerts(db, site_id, account_id, result, checked_at):
    """Called only by trusted broker, inside its snapshot transaction."""
    ensure_alert_tables(db)
    if not db.execute("SELECT 1 FROM customer_sites WHERE id=? AND account_id=?", (site_id,account_id)).fetchone():
        return
    db.execute("INSERT OR IGNORE INTO customer_alert_state(site_id) VALUES (?)", (site_id,))
    failed, incident, tls_state, warned_expiry = db.execute(
        "SELECT failed_checks,incident,tls_state,warned_expiry FROM customer_alert_state WHERE site_id=?", (site_id,)).fetchone()
    cert = result.get("certificate") or {}
    cert_status = cert.get("status")
    events = []
    # A missing HTTP status without a known TLS failure is indeterminate.
    # Do not infer an outage or recovery from checker unavailability.
    if result.get("healthy") is True:
        failed = 0
        if incident:
            events.append("website_recovered")
            incident = 0
    elif type(result.get("status")) is int or cert_status == "error":
        failed = min(2, failed + 1)
        if failed == 2 and not incident:
            events.append("website_incident")
            incident = 1
    else:
        failed = 0
    # Unknown observations never clear previous verified TLS state.
    if cert_status == "error":
        if tls_state != "error":
            events.append("tls_failure")
        tls_state = "error"
    elif cert_status in ("valid", "warning"):
        if tls_state == "error":
            events.append("tls_restored")
        tls_state = cert_status
        if cert_status == "warning" and cert.get("expires_at") and cert["expires_at"] != warned_expiry:
            events.append("ssl_expiring")
            warned_expiry = cert["expires_at"]
    db.execute("UPDATE customer_alert_state SET failed_checks=?,incident=?,tls_state=?,warned_expiry=? WHERE site_id=?",
               (failed,incident,tls_state,warned_expiry,site_id))
    db.executemany("INSERT INTO customer_alerts(site_id,kind,created_at) VALUES (?,?,?)",
                   [(site_id,kind,checked_at) for kind in events])
    for kind in events:
        enqueue_alert(db, site_id, account_id, kind)
    db.execute("""DELETE FROM customer_alerts WHERE site_id IN
        (SELECT id FROM customer_sites WHERE account_id=?) AND id NOT IN
        (SELECT a.id FROM customer_alerts a JOIN customer_sites s ON s.id=a.site_id
         WHERE s.account_id=? ORDER BY a.id DESC LIMIT ?)""", (account_id,account_id,ALERT_LIMIT))

def list_alerts(path, token):
    account_id = owner(path, token)
    with closing(connect_sites(path)) as db, db:
        ensure_alert_tables(db)
        rows = db.execute("""SELECT a.site_id,s.url,a.kind,a.created_at FROM customer_alerts a
            JOIN customer_sites s ON s.id=a.site_id WHERE s.account_id=?
            ORDER BY a.id DESC LIMIT ?""", (account_id,ALERT_LIMIT)).fetchall()
        return [{"site_id":site_id,"url":url,"kind":kind,"created_at":created}
                for site_id,url,kind,created in rows]
