"""Experimental separate audit socket protocol; no direct network fallback."""
import json
import socket
import sys
import time
from audit_transport import validate_target, collect_approved
from customer_audits import clean_result

SOCKET_PATH = "/run/siteguard-audit.sock"
MAX_REQUEST = 16384
MAX_RESPONSE = 2048
DEADLINE = 10

def handle_request(raw, collector=collect_approved):
    try:
        if len(raw)>MAX_REQUEST or not raw.endswith(b"\n"):
            raise ValueError("Invalid request")
        data = json.loads(raw)
        if not isinstance(data,dict) or set(data)!={"url"}:
            raise ValueError("Invalid request")
        url = validate_target(data["url"])
        # The trusted broker checks account approval. Socket access must
        # be restricted to that broker; this is not independent authorization.
        return clean_result(collector(url,url))
    except Exception:
        return {"state":"unavailable"}

def audit_via_socket(url, socket_path=SOCKET_PATH):
    request = json.dumps({"url":validate_target(url)},ensure_ascii=True).encode("ascii")+b"\n"
    if len(request)>MAX_REQUEST:
        raise ValueError("Request too large")
    end = time.monotonic()+DEADLINE
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
        conn.settimeout(DEADLINE)
        conn.connect(socket_path)
        conn.settimeout(max(.001,end-time.monotonic()))
        conn.sendall(request)
        data = bytearray()
        while not data.endswith(b"\n"):
            remaining = end-time.monotonic()
            if remaining<=0 or len(data)>=MAX_RESPONSE:
                raise ValueError("Response limit")
            conn.settimeout(remaining)
            chunk = conn.recv(MAX_RESPONSE-len(data))
            if not chunk:
                raise ValueError("Incomplete response")
            data.extend(chunk)
        return clean_result(json.loads(data))

if __name__ == "__main__":
    result = handle_request(sys.stdin.buffer.readline(MAX_REQUEST+1))
    print(json.dumps(result,separators=(",",":")),flush=True)
