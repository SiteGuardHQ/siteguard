"""One-request checker protocol. Run under a separate, isolated OS identity."""
import json
import socket
import sys
import time

from customer_sites import normalize_url
from safe_transport import check_public_url

SOCKET_PATH = "/run/siteguard-checker.sock"
MAX_REQUEST = 16384
MAX_RESPONSE = 1024
DEADLINE = 10

def failure():
    return {"healthy": False, "status": None, "response_ms": None, "error": "Check failed"}

def sanitize(result):
    if not isinstance(result, dict):
        raise ValueError("Invalid result")
    status = result.get("status")
    duration = result.get("response_ms")
    if type(status) is not int or not 100 <= status <= 599:
        return failure()
    if type(duration) is not int or not 0 <= duration <= 30000:
        return failure()
    return {"healthy": 200 <= status < 300, "status": status, "response_ms": duration, "redirect_followed": False}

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
