"""Experimental public-only HTTP transport. Requires network egress controls before deployment."""
import http.client
import ipaddress
import socket
import ssl
import time
import subprocess
import sys
import json
from urllib.parse import urlsplit
from customer_sites import normalize_url

def public_address(value):
    ip = ipaddress.ip_address(value)
    return ip.is_global and not ip.is_multicast and not ip.is_reserved and not getattr(ip, "ipv4_mapped", None) and not getattr(ip, "scope_id", None) and not getattr(ip, "sixtofour", None) and not getattr(ip, "teredo", None) and not (ip.version == 6 and ip in ipaddress.ip_network("64:ff9b::/96"))

def resolve_public(host, port):
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not addresses or any(not public_address(item[4][0]) for item in addresses):
        raise ValueError("Non-public DNS destination")
    return addresses[0]

def _check_public_url(url, timeout=5):
    p = urlsplit(normalize_url(url))
    port = 443 if p.scheme == "https" else 80
    started = time.monotonic()
    family, kind, proto, _, address = resolve_public(p.hostname, port)
    connection = http.client.HTTPConnection(p.hostname, port, timeout=timeout)
    sock = socket.socket(family, kind, proto)
    try:
        sock.settimeout(timeout)
        sock.connect(address)
        if p.scheme == "https":
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=p.hostname)
        connection.sock = sock
        target = p.path or "/"
        if p.query:
            target += "?" + p.query
        if not target.isascii():
            raise ValueError("URL path must be percent encoded")
        connection.request("HEAD", target, headers={"User-Agent": "SiteGuard/0.1", "Connection": "close"})
        response = connection.getresponse()
        status = response.status
        response.close()
        return {"status": status, "healthy": 200 <= status < 300, "response_ms": round((time.monotonic()-started)*1000), "redirect_followed": False}
    finally:
        connection.close()
        sock.close()


def check_public_url(url, timeout=5):
    """Bound DNS, TLS and HTTP together using a disposable subprocess."""
    if not 0 < timeout <= 30:
        raise ValueError("Invalid timeout")
    normalized = normalize_url(url)
    result = subprocess.run(
        [sys.executable, "-m", "safe_transport"],
        input=json.dumps({"url": normalized, "timeout": timeout}),
        text=True, capture_output=True, timeout=timeout, check=True,
    )
    return json.loads(result.stdout)

if __name__ == "__main__":
    request = json.load(sys.stdin)
    print(json.dumps(_check_public_url(request["url"], request["timeout"])))
