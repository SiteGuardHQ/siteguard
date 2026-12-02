"""Read-only local API for SiteGuard monitoring results."""
import os
import secrets
from fastapi import FastAPI, Query, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from database import snapshots

app = FastAPI(title="SiteGuard API", version="0.1.0", description="Read-only monitoring API; requires a configured bearer token.")

bearer = HTTPBearer(auto_error=False)

def require_token(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    token = os.environ.get("SITEGUARD_API_TOKEN", "")
    if len(token) < 32:
        raise HTTPException(503, "API authentication is not configured")
    if not credentials or not secrets.compare_digest(credentials.credentials.encode(), token.encode()):
        raise HTTPException(401, "Unauthorized", headers={"WWW-Authenticate": "Bearer"})

def database_path():
    return os.environ.get("SITEGUARD_DB", "siteguard.db")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/api/v1/history", dependencies=[Depends(require_token)])
def history(limit: int = Query(100, ge=1, le=500)):
    return {"snapshots": snapshots(database_path(), limit)}

@app.get("/api/v1/latest", dependencies=[Depends(require_token)])
def latest():
    records = snapshots(database_path(), 1)
    return {"snapshot": records[0] if records else None}

@app.get("/api/v1/summary", dependencies=[Depends(require_token)])
def summary():
    records = snapshots(database_path(), 1)
    results = records[0]["results"] if records else []
    healthy = sum(bool(item["healthy"]) for item in results)
    return {"total": len(results), "healthy": healthy, "unhealthy": len(results)-healthy, "checked_at": records[0]["checked_at"] if records else None}

from customer_api import router as customer_router
app.include_router(customer_router)
