"""Opt-in pilot mail outbox. No delivery unless explicitly enabled by operator."""
import os
import re
import ssl
import time
import smtplib
from pathlib import Path
from contextlib import closing
from email.message import EmailMessage
from urllib.parse import urlsplit

from customer_sites import connect_sites
from pilot_policy import ensure_approvals

LABELS = {
    "domain_manual_renewal": "Manually supplied domain renewal date reminder",
    "domain_expiring": "Domain registration expiry warning",
    "website_incident": "Repeated unsuccessful website checks",
    "website_recovered": "Website check recovered",
    "ssl_expiring": "SSL certificate expires soon",
    "tls_failure": "TLS verification failed",
    "tls_restored": "TLS verification restored",
}
DAILY_LIMIT = 20
MAX_BATCH = 5
MAX_AGE = 86400

def mailbox(value):
    # Deliberately conservative ASCII mailbox subset for the private pilot.
    if not isinstance(value, str) or len(value) > 254 or not re.fullmatch(
        r"[A-Za-z0-9_+.-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", value
    ) or ".." in value or value.startswith(".") or value.split("@")[0].endswith("."):
        raise ValueError("Invalid mailbox")
    return value

def ensure_email_tables(db):
    ensure_approvals(db)
    db.execute("""CREATE TABLE IF NOT EXISTS customer_email_preferences (
        account_id TEXT PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
        verified_email TEXT NOT NULL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS customer_email_outbox (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        site_id TEXT NOT NULL REFERENCES customer_sites(id) ON DELETE CASCADE,
        account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        created INTEGER NOT NULL,
        state TEXT NOT NULL DEFAULT 'pending'
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS customer_email_account ON customer_email_outbox(account_id,created)")

def set_verified_recipient(path, account_id, verified_email=None):
    """Trusted operator only. Confirm mailbox ownership and consent externally first.

    Passing None withdraws consent. No customer-facing route calls this function.
    """
    with closing(connect_sites(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_email_tables(db)
        row = db.execute("SELECT email FROM accounts WHERE id=?", (account_id,)).fetchone()
        if row is None:
            raise ValueError("Unknown account")
        if verified_email is not None:
            verified_email = mailbox(verified_email)
            if verified_email != row[0]:
                raise ValueError("Recipient must match account address")
            db.execute("INSERT INTO customer_email_preferences VALUES (?,?) ON CONFLICT(account_id) DO UPDATE SET verified_email=excluded.verified_email", (account_id,verified_email))
        else:
            db.execute("DELETE FROM customer_email_preferences WHERE account_id=?", (account_id,))
            db.execute("UPDATE customer_email_outbox SET state='cancelled' WHERE account_id=? AND state='pending'", (account_id,))

def enqueue_alert(db, site_id, account_id, kind, now=None):
    """Called within trusted alert transaction; never performs network I/O."""
    if os.getenv("SITEGUARD_EMAIL_ENABLED") != "1" or kind not in LABELS:
        return
    now = int(time.time()) if now is None else int(now)
    ensure_email_tables(db)
    db.execute("DELETE FROM customer_email_outbox WHERE created <= ?", (now-MAX_AGE,))
    if not db.execute("""SELECT 1 FROM customer_email_preferences p
        JOIN accounts a ON a.id=p.account_id JOIN customer_sites s ON s.account_id=a.id
        JOIN pilot_approvals v ON v.account_id=a.id AND v.url=s.url
        WHERE a.id=? AND s.id=? AND p.verified_email=a.email""", (account_id,site_id)).fetchone():
        return
    if db.execute("SELECT COUNT(*) FROM customer_email_outbox WHERE account_id=?", (account_id,)).fetchone()[0] >= DAILY_LIMIT:
        return
    db.execute("INSERT INTO customer_email_outbox(site_id,account_id,kind,created) VALUES (?,?,?,?)", (site_id,account_id,kind,now))

def build_message(sender, recipient, url, kind):
    host = urlsplit(url).hostname
    if not host or kind not in LABELS:
        raise ValueError("Invalid notification")
    msg = EmailMessage()
    msg["From"] = mailbox(sender)
    msg["To"] = mailbox(recipient)
    msg["Subject"] = "SiteGuard: " + LABELS[kind]
    msg.set_content(LABELS[kind] + "\n\nWebsite hostname: " + host +
                    "\n\nOpen your SiteGuard workspace to review monitoring results. "
                    "A failed check does not prove a website is inaccessible to everyone. "
                    "Contact the pilot operator to stop email alerts.\n")
    return msg

def claim_one(path):
    # Mark attempted before delivery: never automatically retry an ambiguous send.
    with closing(connect_sites(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_email_tables(db)
        db.execute("DELETE FROM customer_email_outbox WHERE created <= ?", (int(time.time())-MAX_AGE,))
        row = db.execute("""SELECT q.id,a.email,s.url,q.kind FROM customer_email_outbox q
            JOIN customer_sites s ON s.id=q.site_id AND s.account_id=q.account_id
            JOIN accounts a ON a.id=q.account_id
            JOIN customer_email_preferences p ON p.account_id=a.id AND p.verified_email=a.email
            JOIN pilot_approvals v ON v.account_id=a.id AND v.url=s.url
            WHERE q.state='pending' ORDER BY q.id LIMIT 1""").fetchone()
        if row:
            db.execute("UPDATE customer_email_outbox SET state='attempted' WHERE id=?", (row[0],))
        return row

def deliver_batch(path, send=None):
    """Separate bounded mail task. No sends in CI or by default."""
    if os.getenv("SITEGUARD_EMAIL_ENABLED") != "1":
        return 0
    sender = mailbox(os.environ["SITEGUARD_SMTP_FROM"])
    if send is None:
        host = os.environ["SITEGUARD_SMTP_HOST"]
        username = os.environ["SITEGUARD_SMTP_USERNAME"]
        credential_dir = os.getenv("CREDENTIALS_DIRECTORY")
        password = (Path(credential_dir, "smtp-password").read_text().strip()
                    if credential_dir else os.environ["SITEGUARD_SMTP_PASSWORD"])
        if not host or not username or not password:
            raise ValueError("SMTP configuration incomplete")
        def send(message):
            with smtplib.SMTP_SSL(host, 465, timeout=10, context=ssl.create_default_context()) as smtp:
                smtp.login(username,password)
                if smtp.send_message(message):
                    raise RuntimeError("Delivery refused")
    attempted = 0
    for _ in range(MAX_BATCH):
        row = claim_one(path)
        if row is None:
            break
        item_id, recipient, url, kind = row
        attempted += 1
        try:
            send(build_message(sender,recipient,url,kind))
            state = "accepted"
        except Exception:
            # Do not retain SMTP exception text, recipient data or credentials in logs.
            state = "uncertain"
        with closing(connect_sites(path)) as db, db:
            db.execute("UPDATE customer_email_outbox SET state=? WHERE id=? AND state='attempted'", (state,item_id))
    return attempted

if __name__ == "__main__":
    if os.getenv("SITEGUARD_EMAIL_ENABLED") != "1":
        raise SystemExit("Customer email disabled")
    deliver_batch(os.environ["SITEGUARD_ACCOUNTS_DB"])
