"""Experimental public-only HTTP transport. Requires network egress controls before deployment."""
import http.client
import ipaddress
import socket
import ssl
import time
import subprocess
import sys
import json
import os
import math
from datetime import datetime, timezone
from urllib.parse import urlsplit
from customer_sites import normalize_url

# Conservative initial pilot policy: reject special-use ranges even where
# individual addresses may be marked globally reachable by ipaddress.
BLOCKED_V4 = tuple(ipaddress.ip_network(value) for value in (
    "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8",
    "169.254.0.0/16", "172.16.0.0/12", "192.0.0.0/24",
    "192.0.2.0/24", "192.88.99.0/24", "192.168.0.0/16",
    "198.18.0.0/15", "198.51.100.0/24", "203.0.113.0/24",
    "224.0.0.0/4", "240.0.0.0/4",
))

def public_address(value):
    try:
        ip = ipaddress.ip_address(value)
    except (ValueError, TypeError):
        return False
    if not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback or ip.is_link_local:
        return False
    if ip.version == 4:
        return not any(ip in network for network in BLOCKED_V4)
    return not (ip.ipv4_mapped or ip.scope_id or ip.sixtofour or ip.teredo or
                ip in ipaddress.ip_network("64:ff9b::/96") or
                ip in ipaddress.ip_network("64:ff9b:1::/48"))

def resolve_public(host, port):
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    # Reject mixed public/private answers before choosing a connection.
    if not addresses:
        raise ValueError("No DNS destination")
    candidates = []
    for family, kind, proto, _, address in addresses:
        if family not in (socket.AF_INET, socket.AF_INET6) or kind != socket.SOCK_STREAM:
            raise ValueError("Unsupported DNS destination")
        if address[1] != port or not public_address(address[0]):
            raise ValueError("Non-public DNS destination")
        ip = ipaddress.ip_address(address[0])
        if family == socket.AF_INET and ip.version == 4 and len(address) == 2:
            candidates.append((family, kind, proto, "", (str(ip), port)))
        elif family != socket.AF_INET6 or ip.version != 6 or len(address) != 4 or address[3] != 0:
            raise ValueError("Invalid DNS destination")
    if not candidates:
        raise ValueError("Public IPv4 destination required for initial pilot")
    return candidates[0]

class PinnedHTTPConnection(http.client.HTTPConnection):
    """Never let http.client open a fresh hostname-based connection."""
    def connect(self):
        raise OSError("Unvalidated reconnect blocked")

def certificate_details(certificate, now=None):
    """Read expiry from an already verified TLS connection."""
    expires = datetime.fromtimestamp(ssl.cert_time_to_seconds(certificate["notAfter"]), timezone.utc)
    now = datetime.now(timezone.utc) if now is None else now
    remaining = (expires - now).total_seconds() / 86400
    return {"status": "error" if remaining < 0 else "warning" if remaining <= 30 else "valid",
            "expires_at": expires.isoformat(), "days_remaining": math.floor(remaining)}

def _check_public_url(url, timeout=5):
    p = urlsplit(normalize_url(url))
    port = 443 if p.scheme == "https" else 80
    started = time.monotonic()
    family, kind, proto, _, address = resolve_public(p.hostname, port)
    connection = PinnedHTTPConnection(p.hostname, port, timeout=timeout)
    connection.auto_open = 0
    sock = socket.socket(family, kind, proto)
    certificate = {"status": "not_applicable", "expires_at": None, "days_remaining": None}
    try:
        sock.settimeout(timeout)
        sock.connect(address)
        if p.scheme == "https":
            try:
                sock = ssl.create_default_context().wrap_socket(sock, server_hostname=p.hostname)
            except ssl.SSLError:
                return {"status": None, "healthy": False, "response_ms": None,
                        "certificate": {"status": "error", "expires_at": None, "days_remaining": None}}
            try:
                certificate = certificate_details(sock.getpeercert())
            except (ValueError, KeyError, TypeError, OverflowError, OSError):
                certificate = {"status": "unknown", "expires_at": None, "days_remaining": None}
        connection.sock = sock
        target = p.path or "/"
        if p.query:
            target += "?" + p.query
        if not target.isascii():
            raise ValueError("URL path must be percent encoded")
        try:
            connection.request("HEAD", target, headers={"User-Agent": "SiteGuard/0.1", "Connection": "close"})
            response = connection.getresponse()
            status = response.status
            response.close()
        except (OSError, http.client.HTTPException):
            return {"status": None, "healthy": False, "response_ms": None, "certificate": certificate}
        return {"status": status, "healthy": 200 <= status < 300 and certificate["status"] != "error", "response_ms": round((time.monotonic()-started)*1000), "redirect_followed": False, "certificate": certificate}
    finally:
        connection.close()
        sock.close()


def check_public_url(url, timeout=5):
    """Bound DNS, TLS and HTTP together using a disposable subprocess."""
    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or not math.isfinite(timeout) or not 0 < timeout <= 30:
        raise ValueError("Invalid timeout")
    normalized = normalize_url(url)
    # Do not pass account/API tokens, proxy settings or Python import overrides.
    # This is not filesystem or network isolation; those are deployment gates.
    env = {"PATH": os.defpath, "LANG": "C.UTF-8"}
    result = subprocess.run(
        [sys.executable, "-E", "-s", "-m", "safe_transport"],
        input=json.dumps({"url": normalized, "timeout": timeout}),
        text=True, capture_output=True, timeout=timeout, check=True, env=env,
        cwd=os.path.dirname(os.path.abspath(__file__)),
    )
    return json.loads(result.stdout)

if __name__ == "__main__":
    request = json.load(sys.stdin)
    print(json.dumps(_check_public_url(request["url"], request["timeout"])))
