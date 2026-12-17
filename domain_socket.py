"""Broker-side transport. Socket must be provisioned by trusted operator."""
import json
import socket
import time

SOCKET = "/run/siteguard-domain.sock"
MAX_RESPONSE = 8192

def collect(domain):
    deadline = time.monotonic()+10
    try:
        request = json.dumps({"domain":domain},ensure_ascii=True).encode()+b"\n"
        if len(request)>1024:
            return None
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
            conn.settimeout(10)
            conn.connect(SOCKET)
            conn.sendall(request)
            conn.shutdown(socket.SHUT_WR)
            data = bytearray()
            while True:
                remaining = deadline-time.monotonic()
                if remaining<=0:
                    return None
                conn.settimeout(remaining)
                chunk = conn.recv(min(4096,MAX_RESPONSE+1-len(data)))
                if not chunk:
                    break
                data.extend(chunk)
                if len(data)>MAX_RESPONSE:
                    return None
            result = json.loads(data)
            return result if isinstance(result,dict) else None
    except (OSError,ValueError,RecursionError):
        return None
