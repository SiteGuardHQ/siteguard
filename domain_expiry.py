"""Offline RDAP expiry interpretation. No customer-controlled network requests."""
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

def domain_candidate(url):
    """Exact hostname only; operator must confirm registrable domain."""
    host = urlsplit(url).hostname or ""
    if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", host):
        raise ValueError("Invalid hostname")
    return host

def expiry_status(domain, record, now=None):
    """Interpret a trusted registry RDAP response; never follow links."""
    unknown = {"state": "unavailable"}
    if not isinstance(record, dict) or record.get("objectClassName") != "domain":
        return unknown
    if not isinstance(record.get("ldhName"), str) or record["ldhName"].lower() != domain.lower():
        return unknown
    events = record.get("events")
    if not isinstance(events, list) or len(events) > 100:
        return unknown
    dates = set()
    for event in events:
        if not isinstance(event, dict):
            return unknown
        if event.get("eventAction") == "expiration":
            value = event.get("eventDate")
            if not isinstance(value, str) or len(value) > 64:
                return unknown
            try:
                date = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if date.tzinfo is None:
                    return unknown
                dates.add(date.astimezone(timezone.utc))
            except (ValueError, OverflowError):
                return unknown
    if len(dates) != 1:
        return unknown
    expiry = dates.pop()
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("Timezone required")
    remaining = (expiry - now).total_seconds()
    return {"state": "expired" if remaining <= 0 else "warning" if remaining <= 30*86400 else "valid",
            "expires_at": expiry.isoformat()}
