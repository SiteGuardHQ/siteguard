"""SiteGuard HTTP availability monitor."""
from ssl_monitor import check_certificate
from history import append_history
from database import save_snapshot
from notifications import notify_discord
import os
import sys
import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

def check(url, timeout=10):
    started = time.monotonic()
    status, error = None, None
    try:
        with urlopen(Request(url, headers={"User-Agent": "SiteGuard/0.1"}), timeout=timeout) as response:
            status = response.status
    except HTTPError as exc:
        status, error = exc.code, str(exc)
    except (URLError, OSError, ValueError) as exc:
        error = str(exc)
    return {"url": url, "status": status, "response_ms": round((time.monotonic()-started)*1000), "healthy": status is not None and 200 <= status < 400, "error": error}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="sites.json")
    parser.add_argument("--output", default="report.json")
    parser.add_argument("--history", default="history.jsonl")
    parser.add_argument('--database', default=os.environ.get('SITEGUARD_DB', 'siteguard.db'))
    args = parser.parse_args()
    urls = json.loads(Path(args.config).read_text(encoding="utf-8"))
    if not isinstance(urls, list) or not urls or any(not isinstance(u, str) or not u.startswith(("https://", "http://")) for u in urls):
        parser.error("Expected a nonempty JSON list of HTTP(S) URLs")
    results = [check(url) for url in urls]
    for result in results:
        result["certificate"] = check_certificate(result["url"])
        if result["certificate"]["status"] == "error":
            result["healthy"] = False
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "results": results}
    Path(args.output).write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    append_history(args.history, report)
    save_snapshot(args.database, report)
    print(json.dumps(report, indent=2))
    try:
        notify_discord(os.environ.get("DISCORD_WEBHOOK_URL"), results)
    except (OSError, ValueError):
        print("Discord notification failed; check webhook configuration.", file=sys.stderr)
        return 1
    return 0 if all(r["healthy"] for r in results) else 1

if __name__ == "__main__":
    raise SystemExit(main())
