"""Private pilot audit history. No network calls or public routes."""
import json
from contextlib import closing
from datetime import datetime, timezone
from customer_sites import connect_sites, owner
from pilot_policy import ensure_approvals, approved

HISTORY_LIMIT = 30
CHECKS = ("page_title", "meta_description", "canonical", "viewport",
          "hsts_present", "csp_present", "nosniff_present")
DISCOVERY = ("jsonld_tag_present", "possible_noindex")

def clean_result(result):
    if not isinstance(result, dict):
        raise ValueError("Invalid audit")
    if result.get("state") == "unavailable":
        return {"state": "unavailable"}
    if result.get("state") != "assessed":
        raise ValueError("Invalid audit state")
    a = result.get("assessment")
    if not isinstance(a, dict):
        raise ValueError("Invalid assessment")
    clean = {}
    for name, keys in (("checks", CHECKS), ("discovery", DISCOVERY)):
        values = a.get(name)
        if not isinstance(values, dict) or any(type(values.get(k)) is not bool for k in keys):
            raise ValueError("Invalid indicators")
        clean[name] = {k: values[k] for k in keys}
    passed = sum(clean["checks"].values())
    clean.update(passed=passed, total=len(CHECKS), presence_score=round(100*passed/len(CHECKS)))
    return {"state": "assessed", "assessment": clean}

def connect_history(path):
    db = connect_sites(path)
    ensure_approvals(db)
    db.execute("""CREATE TABLE IF NOT EXISTS customer_audits (
        id INTEGER PRIMARY KEY, site_id TEXT NOT NULL REFERENCES customer_sites(id) ON DELETE CASCADE,
        checked_at TEXT NOT NULL, payload TEXT NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS customer_audit_site ON customer_audits(site_id,id)")
    return db

def save_audit(path, account_id, site_id, url, result):
    """Trusted worker only; recheck exact target and approval in transaction."""
    payload = json.dumps(clean_result(result))
    with closing(connect_history(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM customer_sites WHERE id=? AND account_id=? AND url=?", (site_id,account_id,url)).fetchone() or not approved(db,account_id,url):
            return False
        db.execute("INSERT INTO customer_audits(site_id,checked_at,payload) VALUES (?,?,?)",
                   (site_id,datetime.now(timezone.utc).isoformat(),payload))
        db.execute("DELETE FROM customer_audits WHERE site_id=? AND id NOT IN (SELECT id FROM customer_audits WHERE site_id=? ORDER BY id DESC LIMIT ?)", (site_id,site_id,HISTORY_LIMIT))
        return True

def read_audits(path, token, site_id, limit=HISTORY_LIMIT):
    account = owner(path, token)
    if type(limit) is not int or not 1 <= limit <= HISTORY_LIMIT:
        raise ValueError("Invalid limit")
    with closing(connect_history(path)) as db:
        rows = db.execute("""SELECT a.checked_at,a.payload FROM customer_audits a
            JOIN customer_sites s ON s.id=a.site_id
            JOIN pilot_approvals p ON p.account_id=s.account_id AND p.url=s.url
            WHERE s.account_id=? AND s.id=? ORDER BY a.id DESC LIMIT ?""",
            (account,site_id,limit)).fetchall()
        return [{"checked_at": timestamp, **json.loads(payload)} for timestamp,payload in rows]
