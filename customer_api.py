"""Experimental customer API; disabled by default. HTTPS required."""
import os
import sqlite3
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field
from accounts import authenticate, create_account
from rate_limits import allow_attempt
from sessions import create_session, revoke_session, session_account, SESSION_SECONDS
from workspaces import read_workspace_history

def enabled():
    if os.getenv("SITEGUARD_CUSTOMER_API") != "1":
        raise HTTPException(404)

class PrivateResponseRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()
        async def private_handler(request):
            try:
                response = await handler(request)
            except HTTPException as exc:
                exc.headers = {**(exc.headers or {}), "Cache-Control": "no-store"}
                raise
            response.headers["Cache-Control"] = "no-store"
            return response
        return private_handler

router = APIRouter(prefix="/api/customer", dependencies=[Depends(enabled)], route_class=PrivateResponseRoute)
COOKIE = "__Host-siteguard"

def path():
    return os.environ.get("SITEGUARD_ACCOUNTS_DB", "accounts.db")

def origin_check(request: Request):
    origin = os.getenv("SITEGUARD_CUSTOMER_ORIGIN", "")
    if not origin.startswith("https://") or request.headers.get("origin") != origin:
        raise HTTPException(403, "Invalid origin")

class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=256)

@router.post("/register", dependencies=[Depends(origin_check)])
def register(body: Credentials):
    if os.getenv("SITEGUARD_REGISTRATION") != "1" or os.getenv("SITEGUARD_PRIVATE_PILOT") == "1":
        raise HTTPException(403, "Registration disabled")
    if not allow_attempt(path(), "register", body.email):
        raise HTTPException(429, "Too many attempts", headers={"Retry-After": "900"})
    try:
        create_account(path(), body.email, body.password)
    except (ValueError, sqlite3.IntegrityError):
        raise HTTPException(400, "Unable to register")
    return {"status": "created"}

@router.post("/login", dependencies=[Depends(origin_check)])
def login(body: Credentials, request: Request, response: Response):
    if not allow_attempt(path(), "login", body.email):
        raise HTTPException(429, "Too many attempts", headers={"Retry-After": "900"})
    account = authenticate(path(), body.email, body.password)
    if not account:
        raise HTTPException(401, "Invalid credentials")
    old = request.cookies.get(COOKIE)
    if old:
        revoke_session(path(), old)
    token = create_session(path(), account)
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, secure=True, httponly=True, samesite="strict", path="/")
    response.headers["Cache-Control"] = "no-store"
    return {"status": "authenticated"}

@router.post("/logout", dependencies=[Depends(origin_check)])
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        revoke_session(path(), token)
    response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="strict")
    return {"status": "signed out"}

@router.get("/history")
def history(request: Request, response: Response):
    try:
        records = read_workspace_history(path(), request.cookies.get(COOKIE))
    except PermissionError:
        raise HTTPException(401, "Unauthorized")
    response.headers["Cache-Control"] = "no-store"
    return {"snapshots": records}


from customer_sites import add_site, list_sites, remove_site

class Website(BaseModel):
    url: str = Field(min_length=1, max_length=2048)

@router.get("/sites")
def websites(request: Request, response: Response):
    try:
        sites = list_sites(path(), request.cookies.get(COOKIE))
    except PermissionError:
        raise HTTPException(401, "Unauthorized")
    response.headers["Cache-Control"] = "no-store"
    return {"sites": sites}

@router.post("/sites", dependencies=[Depends(origin_check)])
def website_add(body: Website, request: Request):
    try:
        return {"id": add_site(path(), request.cookies.get(COOKIE), body.url, require_approval=os.getenv("SITEGUARD_PRIVATE_PILOT") == "1")}
    except PermissionError:
        raise HTTPException(401, "Unauthorized")
    except (ValueError, sqlite3.IntegrityError):
        raise HTTPException(400, "Invalid, unapproved, duplicate or over-limit website")

@router.delete("/sites/{site_id}", dependencies=[Depends(origin_check)])
def website_remove(site_id: str, request: Request):
    try:
        removed = remove_site(path(), request.cookies.get(COOKIE), site_id)
    except PermissionError:
        raise HTTPException(401, "Unauthorized")
    if not removed:
        raise HTTPException(404, "Website not found")
    return {"status": "removed"}


from customer_alerts import list_alerts

@router.get("/alerts")
def alerts(request: Request, response: Response):
    try:
        records = list_alerts(path(), request.cookies.get(COOKIE))
    except PermissionError:
        raise HTTPException(401, "Unauthorized")
    response.headers["Cache-Control"] = "no-store"
    return {"alerts": records}


@router.get("/sites/{site_id}/audits")
def website_audits(site_id: str, request: Request, response: Response):
    if os.getenv("SITEGUARD_CUSTOMER_AUDITS") != "1" or os.getenv("SITEGUARD_PRIVATE_PILOT") != "1":
        raise HTTPException(404, headers={"Cache-Control": "no-store"})
    from customer_audits import read_audits
    try:
        records = read_audits(path(), request.cookies.get(COOKIE), site_id)
    except PermissionError:
        raise HTTPException(401, "Unauthorized")
    response.headers["Cache-Control"] = "no-store"
    return {"audits": records}


@router.get("/sites/{site_id}/domain")
def website_domain(site_id: str, request: Request, response: Response):
    if os.getenv("SITEGUARD_CUSTOMER_DOMAINS") != "1" or os.getenv("SITEGUARD_PRIVATE_PILOT") != "1":
        raise HTTPException(404, headers={"Cache-Control": "no-store"})
    from contextlib import closing
    from customer_sites import owner, connect_sites
    from domain_monitor import ensure_tables
    from domain_manual import ensure_manual_tables
    from pilot_policy import approved
    try:
        account = owner(path(), request.cookies.get(COOKIE))
    except PermissionError:
        raise HTTPException(401, "Unauthorized", headers={"Cache-Control": "no-store"})
    with closing(connect_sites(path())) as db, db:
        ensure_tables(db)
        ensure_manual_tables(db)
        row = db.execute("""SELECT s.url,d.domain,d.state,d.expires_at,d.checked_at,m.renewal_date
            FROM customer_sites s LEFT JOIN customer_domains d ON d.site_id=s.id
            LEFT JOIN customer_domain_manual m ON m.site_id=d.site_id AND m.domain=d.domain
            WHERE s.id=? AND s.account_id=?""",(site_id,account)).fetchone()
        if not row or not approved(db,account,row[0]):
            raise HTTPException(404, headers={"Cache-Control": "no-store"})
    response.headers["Cache-Control"] = "no-store"
    return {"domain":row[1],"state":row[2] or "unavailable","expires_at":row[3],"checked_at":row[4],"manual_renewal_date":row[5],"date_source":"registry" if row[3] else "manual" if row[5] else None}


@router.get("/sites/{site_id}/report")
def website_report(site_id: str, request: Request, response: Response):
    """Return the latest approved, account-scoped saved assessment only."""
    if os.getenv("SITEGUARD_CUSTOMER_AUDITS") != "1" or os.getenv("SITEGUARD_PRIVATE_PILOT") != "1":
        raise HTTPException(404, headers={"Cache-Control": "no-store"})
    from customer_audits import read_audits
    from audit_report import report_from_saved_audit
    try:
        records = read_audits(path(), request.cookies.get(COOKIE), site_id, limit=1)
    except PermissionError:
        raise HTTPException(401, "Unauthorized", headers={"Cache-Control": "no-store"})
    response.headers["Cache-Control"] = "no-store"
    if not records:
        raise HTTPException(404, "Report not available", headers={"Cache-Control": "no-store"})
    try:
        report = report_from_saved_audit(records[0])
    except ValueError:
        raise HTTPException(503, "Report unavailable", headers={"Cache-Control": "no-store"})
    return {"checked_at": records[0]["checked_at"], "report": report}


@router.get("/sites/{site_id}/report/download")
def website_report_download(site_id: str, request: Request, response: Response):
    from fastapi.responses import PlainTextResponse
    from audit_report import render_text
    data = website_report(site_id, request, response)
    report = data["report"]
    if report["state"] == "assessed":
        body = render_text(report)
    else:
        body = "SiteGuardHQ | Offline website assessment\nAssessment unavailable; no conclusions can be drawn.\n"
    return PlainTextResponse(
        "Assessment time: " + data["checked_at"] + "\n" + body,
        headers={"Cache-Control": "no-store",
                 "Content-Disposition": 'attachment; filename="siteguard-report.txt"',
                 "X-Content-Type-Options": "nosniff"},
    )


@router.get("/allowance")
def website_allowance(request: Request, response: Response):
    from contextlib import closing
    from customer_sites import owner, connect_sites
    from entitlements import site_limit
    try:
        account = owner(path(), request.cookies.get(COOKIE))
    except PermissionError:
        raise HTTPException(401, "Unauthorized")
    with closing(connect_sites(path())) as db:
        limit = site_limit(db, account)
    response.headers["Cache-Control"] = "no-store"
    return {"site_limit": limit}
