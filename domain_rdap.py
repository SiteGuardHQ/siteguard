"""Restricted collector candidate; deploy only inside reviewed egress sandbox."""
import http.client
import ipaddress
import json
import re
import socket
import ssl
import time

# Deliberately limited initial coverage. No redirects or customer endpoints.
REGISTRIES = {"com": ("rdap.verisign.com", "/com/v1/domain/"),
              "net": ("rdap.verisign.com", "/net/v1/domain/"),
              "uk": ("rdap.nominet.uk", "/uk/domain/")}
MAX_BYTES = 131072

def lookup(domain):
    if not isinstance(domain,str) or len(domain)>253 or not re.fullmatch(
            r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+",domain):
        return None
    registry = REGISTRIES.get(domain.rsplit(".",1)[-1])
    if not registry:
        return None
    host,prefix = registry
    deadline = time.monotonic()+8
    conn = None
    try:
        addresses = socket.getaddrinfo(host,443,socket.AF_INET,socket.SOCK_STREAM)
        ips = {row[4][0] for row in addresses}
        if not ips or any((not ipaddress.ip_address(ip).is_global or ipaddress.ip_address(ip).is_multicast) for ip in ips):
            return None
        def remaining():
            value = deadline-time.monotonic()
            if value <= 0:
                raise TimeoutError()
            return value
        conn = http.client.HTTPSConnection(host,443,timeout=remaining(),context=ssl.create_default_context())
        # Pin the resolved public address while preserving TLS hostname checks.
        conn._create_connection = lambda address, timeout=None, source_address=None: socket.create_connection((sorted(ips)[0],443),remaining())
        conn.request("GET",prefix+domain,headers={"Accept":"application/rdap+json","Accept-Encoding":"identity","Connection":"close"})
        conn.sock.settimeout(remaining())
        transport = conn.sock
        response = conn.getresponse()
        if response.status != 200 or response.getheader("Content-Encoding","identity").lower() != "identity":
            return None
        if response.getheader("Content-Type","").split(";")[0].strip().lower() not in ("application/rdap+json","application/json"):
            return None
        data = bytearray()
        while True:
            remaining()
            if transport:
                transport.settimeout(remaining())
            chunk = response.read1(min(8192,MAX_BYTES+1-len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data)>MAX_BYTES:
                return None
        record = json.loads(data)
        if not isinstance(record,dict):
            return None
        # Return only fields needed by the expiry parser, never contacts.
        events = record.get("events")
        if not isinstance(events,list) or len(events)>100 or any(not isinstance(e,dict) for e in events):
            return None
        return {"objectClassName":record.get("objectClassName"),"ldhName":record.get("ldhName"),
                "events":[{"eventAction":e.get("eventAction"),"eventDate":e.get("eventDate")} for e in events if e.get("eventAction")=="expiration"]}
    except (OSError,ValueError,http.client.HTTPException,RecursionError):
        return None
    finally:
        if conn:
            conn.close()
