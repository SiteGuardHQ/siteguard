"""Read-only local API for SiteGuard monitoring results."""
import os
from fastapi import FastAPI, Query
from database import snapshots

app = FastAPI(title="SiteGuard API", version="0.1.0", description="Local read-only monitoring API. No authentication; do not expose publicly.")

def database_path():
    return os.environ.get("SITEGUARD_DB", "siteguard.db")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/api/v1/history")
def history(limit: int = Query(100, ge=1, le=500)):
    return {"snapshots": snapshots(database_path(), limit)}

@app.get("/api/v1/latest")
def latest():
    records = snapshots(database_path(), 1)
    return {"snapshot": records[0] if records else None}

@app.get("/api/v1/summary")
def summary():
    records = snapshots(database_path(), 1)
    results = records[0]["results"] if records else []
    healthy = sum(bool(item["healthy"]) for item in results)
    return {"total": len(results), "healthy": healthy, "unhealthy": len(results)-healthy, "checked_at": records[0]["checked_at"] if records else None}
