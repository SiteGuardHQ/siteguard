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
        if renewal_date is None:
            db.execute("DELETE FROM customer_domain_manual WHERE site_id=?",(site,))
        else:
            db.execute("""INSERT INTO customer_domain_manual VALUES (?,?,?)
                ON CONFLICT(site_id) DO UPDATE SET domain=excluded.domain,
                renewal_date=excluded.renewal_date""",(site,row[1],renewal_date))
