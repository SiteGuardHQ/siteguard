"""Experimental HTTPS audit collector. Not wired to any live service.
Run only under reviewed OS egress isolation with an explicitly approved URL.
"""
import http.client
import json
import os
import socket
import ssl
import subprocess
import sys
from urllib.parse import urlsplit
from customer_sites import normalize_url
from safe_transport import resolve_public, PinnedHTTPConnection
from website_audit import assess

MAX_BYTES = 256000
TIMEOUT = 8
HEADERS = ("strict-transport-security", "content-security-policy",
           "x-content-type-options", "x-robots-tag")

def unavailable():
    return {"state": "unavailable"}

def validate_target(url):
    normalized = normalize_url(url)
    p = urlsplit(normalized)
    if p.scheme != "https" or p.query or not p.path.isascii():
        raise ValueError("HTTPS without query required")
    return normalized

def assess_response(response):
    if response.status != 200:
        return unavailable()
    if response.headers.get_content_type() != "text/html":
        return unavailable()
    if response.headers.get("Content-Encoding", "identity").strip().lower() != "identity":
        return unavailable()
    lengths = response.headers.get_all("Content-Length", [])
    transfers = response.headers.get_all("Transfer-Encoding", [])
    if len(lengths) > 1 or len(transfers) > 1 or (lengths and transfers):
        return unavailable()
    if transfers and transfers[0].strip().lower() != "chunked":
        return unavailable()
    if lengths and (not lengths[0].isascii() or not lengths[0].isdigit()
                    or len(lengths[0]) > 9 or int(lengths[0]) > MAX_BYTES):
        return unavailable()
    body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES or (lengths and len(body) != int(lengths[0])):
        return unavailable()
    charset = response.headers.get_content_charset() or "utf-8"
    if charset.lower() not in ("utf-8", "utf8", "us-ascii", "ascii"):
        return unavailable()
    headers = {}
    for name in HEADERS:
        values = response.headers.get_all(name, [])
        if values:
            headers[name] = ", ".join(values)
    try:
        return {"state": "assessed", "assessment": assess(body.decode(charset, errors="strict"), headers)}
    except (ValueError, UnicodeError):
        return unavailable()

def _collect(url):
    p = urlsplit(validate_target(url))
    family, kind, proto, _, address = resolve_public(p.hostname, 443)
    conn = PinnedHTTPConnection(p.hostname, 443, timeout=TIMEOUT)
    conn.auto_open = 0
    sock = socket.socket(family, kind, proto)
    try:
        sock.settimeout(TIMEOUT)
        sock.connect(address)
        sock = ssl.create_default_context().wrap_socket(sock, server_hostname=p.hostname)
        conn.sock = sock
        conn.request("GET", p.path or "/", headers={"User-Agent": "SiteGuardHQ-Audit/0.1",
                     "Accept": "text/html", "Accept-Encoding": "identity", "Connection": "close"})
        with conn.getresponse() as response:
            return assess_response(response)
    finally:
        conn.close()
        sock.close()

def collect_approved(url, approved_url):
    """Caller must independently verify account ownership and pilot approval."""
    if validate_target(url) != validate_target(approved_url):
        raise ValueError("Target not approved")
    try:
        result = subprocess.run([sys.executable, "-E", "-s", "-m", "audit_transport"],
            input=json.dumps({"url": validate_target(url)}), text=True,
            capture_output=True, check=True, timeout=TIMEOUT,
            env={"PATH": os.defpath, "LANG": "C.UTF-8"},
            cwd=os.path.dirname(os.path.abspath(__file__)))
        return json.loads(result.stdout)
    except (subprocess.SubprocessError, OSError, ValueError):
        return unavailable()

if __name__ == "__main__":
    try:
        result = _collect(json.load(sys.stdin)["url"])
    except Exception:
        result = unavailable()
    print(json.dumps(result))
