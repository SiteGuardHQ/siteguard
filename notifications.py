"""Optional Discord notifications for unhealthy checks."""
import json
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

def notify_discord(webhook, results):
    if not webhook:
        return 0
    target = urlsplit(webhook)
    if target.scheme != "https" or target.hostname != "discord.com" or not target.path.startswith("/api/webhooks/"):
        raise ValueError("Expected a Discord HTTPS webhook")
    count = 0
    for result in results:
        warning = result.get("certificate", {}).get("status") == "warning"
        if result["healthy"] and not warning:
            continue
        label = "Certificate expiry warning" if result["healthy"] else "Health check failed"
        # Omit URL credentials, query strings and paths from external notifications.
        host = urlsplit(result["url"]).hostname or "unknown"
        payload = {"content": f"SiteGuard: {label} — {host}", "allowed_mentions": {"parse": []}}
        request = Request(webhook, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", "User-Agent": "SiteGuard/0.1"}, method="POST")
        with urlopen(request, timeout=10):
            count += 1
    return count
