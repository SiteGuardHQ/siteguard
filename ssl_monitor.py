"""Check TLS certificate validity and expiration."""
import socket
import ssl
from datetime import datetime, timezone
from urllib.parse import urlsplit

def check_certificate(url, warning_days=30, timeout=10):
    result = {"url": url, "expires_at": None, "days_remaining": None, "status": "unknown", "error": None}
    try:
        target = urlsplit(url)
        if target.scheme != "https" or not target.hostname:
            result["status"] = "not_applicable"
            return result
        context = ssl.create_default_context()
        with socket.create_connection((target.hostname, target.port or 443), timeout=timeout) as sock:
            with context.wrap_socket(sock, server_hostname=target.hostname) as tls:
                certificate = tls.getpeercert()
        expires = datetime.fromtimestamp(ssl.cert_time_to_seconds(certificate["notAfter"]), timezone.utc)
        remaining = (expires - datetime.now(timezone.utc)).total_seconds() / 86400
        result.update(expires_at=expires.isoformat(), days_remaining=int(remaining), status="warning" if remaining <= warning_days else "valid")
    except (OSError, ValueError, KeyError) as exc:
        result.update(status="error", error=str(exc))
    return result
