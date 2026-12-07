"""One-request checker protocol. Run under a separate, isolated OS identity."""
import json
import socket
import sys
import time
from datetime import datetime, timezone

from customer_sites import normalize_url
from safe_transport import check_public_url

SOCKET_PATH = "/run/siteguard-checker.sock"
MAX_REQUEST = 16384
MAX_RESPONSE = 1024
DEADLINE = 10

def failure():
    return {"healthy": False, "status": None, "response_ms": None, "error": "Check failed"}

def sanitize_certificate(value):
    unknown = {"status": "unknown", "expires_at": None, "days_remaining": None}
    if not isinstance(value, dict):
        return unknown
    state = value.get("status")
    expiry = value.get("expires_at")
    days = value.get("days_remaining")
    if state in ("unknown", "not_applicable", "error") and expiry is None and days is None:
        return {"status": state, "expires_at": None, "days_remaining": None}
    if not isinstance(expiry, str) or len(expiry) > 40 or type(days) is not int or not -36500 <= days <= 36500:
        return unknown
    try:
        parsed = datetime.fromisoformat(expiry)
        if parsed.tzinfo is None:
            return unknown
        expiry = parsed.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        return unknown
    if state == "error" and days < 0 or state == "warning" and 0 <= days <= 30 or state == "valid" and days >= 30:
        return {"status": state, "expires_at": expiry, "days_remaining": days}
    return unknown

def sanitize(result):
    if not isinstance(result, dict):
        raise ValueError("Invalid result")
    status = result.get("status")
    duration = result.get("response_ms")
    if type(status) is not int or not 100 <= status <= 599 or type(duration) is not int or not 0 <= duration <= 30000:
        clean = failure()
    else:
        clean = {"healthy": 200 <= status < 300, "status": status, "response_ms": duration, "redirect_followed": False}
    if "certificate" in result:
        clean["certificate"] = sanitize_certificate(result["certificate"])
        if clean["certificate"]["status"] == "error":
            clean["healthy"] = False
    return clean

def handle_request(raw, checker=check_public_url):
    try:
        if not raw.endswith(b"\n") or len(raw) > MAX_REQUEST:
            raise ValueError("Invalid request size")
        request = json.loads(raw)
        if not isinstance(request, dict) or set(request) != {"url"}:
            raise ValueError("Invalid request")
        url = normalize_url(request["url"])
        return sanitize(checker(url))
    except Exception:
        return failure()

def check_via_socket(url, socket_path=SOCKET_PATH):
    """Broker side: no direct HTTP fallback if isolation is unavailable."""
    request = json.dumps({"url": normalize_url(url)}, ensure_ascii=True).encode("ascii") + b"\n"
    if len(request) > MAX_REQUEST:
        raise ValueError("Request too large")
    end = time.monotonic() + DEADLINE
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(DEADLINE)
        conn.connect(socket_path)
        conn.settimeout(max(0.001, end - time.monotonic()))
        conn.sendall(request)
        data = bytearray()
        while not data.endswith(b"\n"):
            remaining = end - time.monotonic()
            if remaining <= 0 or len(data) >= MAX_RESPONSE:
                raise ValueError("Checker response exceeded limits")
            conn.settimeout(remaining)
            chunk = conn.recv(MAX_RESPONSE - len(data))
            if not chunk:
                raise ValueError("Incomplete checker response")
            data.extend(chunk)
        result = json.loads(data)
        return sanitize(result)

def main():
    raw = sys.stdin.buffer.readline(MAX_REQUEST + 1)
    result = handle_request(raw)
    sys.stdout.write(json.dumps(result, separators=(",", ":")) + "\n")
    sys.stdout.flush()

if __name__ == "__main__":
    main()
