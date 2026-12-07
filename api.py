"""Read-only local API for SiteGuard monitoring results."""
import os
import secrets
from datetime import datetime, timezone
from fastapi import FastAPI, Query, Depends, HTTPException
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from database import snapshots

app = FastAPI(title="SiteGuard API", version="0.1.0", description="Read-only monitoring API; requires a configured bearer token.")

@app.middleware("http")
async def prevent_customer_caching(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/api/customer" or request.url.path.startswith("/api/customer/"):
        response.headers["Cache-Control"] = "no-store"
    return response

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    if request.url.path.startswith("/api/customer/"):
        return JSONResponse(status_code=422, content={"detail": "Invalid request"}, headers={"Cache-Control": "no-store"})
    return await request_validation_exception_handler(request, exc)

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

def public_timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.astimezone(timezone.utc).isoformat() if parsed.tzinfo else None
    except (ValueError, OverflowError):
        return None

@app.get("/api/public/live")
def public_live():
    if os.getenv("SITEGUARD_PUBLIC_LIVE") != "1":
        raise HTTPException(404)
    headers = {
        "Access-Control-Allow-Origin": "https://siteguardhq.github.io",
        "Cache-Control": "no-store",
    }
    records = snapshots(database_path(), 1)
    if records:
        record = records[0]
        checked_at = public_timestamp(record.get("checked_at"))
        for item in record.get("results", []):
            if item.get("url") != "https://example.com" or not checked_at:
                continue
            cert = item.get("certificate") or {}
            status = item.get("status")
            duration = item.get("response_ms")
            days = cert.get("days_remaining")
            tls_status = cert.get("status")
            return JSONResponse({
                "checked_at": checked_at,
                "url": "https://example.com",
                "healthy": item.get("healthy") is True,
                "status": status if type(status) is int and 100 <= status <= 599 else None,
                "response_ms": duration if type(duration) is int and duration >= 0 else None,
                "certificate": {
                    "status": tls_status if tls_status in ("valid", "warning", "expired", "error", "skipped") else "unknown",
                    "expires_at": public_timestamp(cert.get("expires_at")),
                    "days_remaining": days if type(days) is int else None,
                },
            }, headers=headers)
    return JSONResponse({"detail": "No public measurement available"}, status_code=503, headers=headers)

from customer_api import router as customer_router
app.include_router(customer_router)

from customer_ui import router as customer_ui_router
app.include_router(customer_ui_router)
