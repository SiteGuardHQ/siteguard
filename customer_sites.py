"""Customer website inventory only. URLs must not be fetched by a worker yet."""
import ipaddress
import re
import secrets
from contextlib import closing
from urllib.parse import urlsplit, urlunsplit
from accounts import connect_accounts
from sessions import session_account
from entitlements import site_limit

MAX_SITES = 5

def normalize_url(value):
    if not isinstance(value, str) or len(value) > 2048 or any(c.isspace() or ord(c)<32 for c in value) or "\\" in value:
        raise ValueError("Invalid URL")
    p = urlsplit(value)
    if p.scheme not in ("http", "https") or not p.hostname or p.username is not None or p.password is not None or p.fragment:
        raise ValueError("Invalid URL")
    host = p.hostname.removesuffix(".").lower()
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("IP literals not allowed")
    host = host.encode("idna").decode("ascii")
    labels = host.split(".")
    if (len(host) > 253 or len(labels) < 2
            or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)
            or not re.search(r"[a-z]", labels[-1])
            or host.endswith((".local", ".localhost", ".internal", ".test", ".invalid", ".onion", ".home.arpa"))):
        raise ValueError("Public hostname required")
    if p.port not in (None, 443 if p.scheme == "https" else 80):
        raise ValueError("Nonstandard port")
    if not (p.path + p.query).isascii() or re.search(r"%(?![0-9a-fA-F]{2})", p.path + p.query):
        raise ValueError("Invalid URL encoding")
    return urlunsplit((p.scheme, host, p.path or "/", p.query, ""))

def connect_sites(path):
    db = connect_accounts(path)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("CREATE TABLE IF NOT EXISTS customer_sites (id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, url TEXT NOT NULL, UNIQUE(account_id,url))")
    return db

def owner(path, token):
    account = session_account(path, token)
    if account is None:
        raise PermissionError("Invalid session")
    return account

def add_site(path, token, url, require_approval=False):
    account = owner(path, token)
    url = normalize_url(url)
    site_id = secrets.token_hex(16)
    with closing(connect_sites(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if require_approval:
            from pilot_policy import approved
            if not approved(db, account, url):
                raise ValueError("Website not approved for this account")
        if db.execute("SELECT COUNT(*) FROM customer_sites WHERE account_id=?", (account,)).fetchone()[0] >= site_limit(db, account):
            raise ValueError("Website limit reached")
        db.execute("INSERT INTO customer_sites VALUES (?,?,?)", (site_id, account, url))
    return site_id

def list_sites(path, token):
    account = owner(path, token)
    with closing(connect_sites(path)) as db:
        return [{"id": row[0], "url": row[1]} for row in db.execute("SELECT id,url FROM customer_sites WHERE account_id=? ORDER BY url", (account,))]

def remove_site(path, token, site_id):
    account = owner(path, token)
    with closing(connect_sites(path)) as db, db:
        return db.execute("DELETE FROM customer_sites WHERE account_id=? AND id=?", (account, site_id)).rowcount == 1
