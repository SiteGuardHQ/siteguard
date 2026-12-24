"""Disposable browser smoke for exact candidate; no real accounts or workers."""
import os
import secrets
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright, expect
from accounts import create_account
from pilot_policy import approve_target, revoke_target
from entitlements import set_tier
from customer_sites import connect_sites
from customer_audits import save_audit
from audit_report import build_report, render_text
from domain_monitor import configure_domain
from domain_manual import set_renewal_date
from contextlib import closing

def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)

def main():
    # Never use real configuration, report files or secrets.
    with tempfile.TemporaryDirectory(prefix="sg-browser-") as tmp:
        d = Path(tmp)
        home = d / "home"
        nss = home / ".local/share/pki/nssdb"
        nss.mkdir(parents=True)
        # Only a disposable home trusts this test CA.
        os.environ["HOME"] = str(home)
        os.environ["XDG_CONFIG_HOME"] = str(home / ".config")
        os.environ["XDG_DATA_HOME"] = str(home / ".local/share")
        run("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
            "-days", "1", "-subj", "/CN=SiteGuard test CA",
            "-addext", "basicConstraints=critical,CA:TRUE",
            "-addext", "keyUsage=critical,keyCertSign,cRLSign",
            "-keyout", str(d/"ca.key"), "-out", str(d/"ca.crt"),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        run("openssl", "req", "-newkey", "rsa:2048", "-nodes",
            "-subj", "/CN=127.0.0.1", "-keyout", str(d/"server.key"),
            "-out", str(d/"server.csr"), stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        (d/"extensions").write_text("subjectAltName=IP:127.0.0.1\nextendedKeyUsage=serverAuth\nbasicConstraints=critical,CA:FALSE\n")
        run("openssl", "x509", "-req", "-in", str(d/"server.csr"),
            "-CA", str(d/"ca.crt"), "-CAkey", str(d/"ca.key"), "-CAcreateserial",
            "-days", "1", "-extfile", str(d/"extensions"), "-out", str(d/"server.crt"),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        run("certutil", "-N", "--empty-password", "-d", "sql:"+str(nss))
        run("certutil", "-A", "-d", "sql:"+str(nss), "-t", "C,,",
            "-n", "SiteGuard disposable test CA", "-i", str(d/"ca.crt"))
        origin = "https://127.0.0.1:18443"
        db = str(d/"accounts.db")
        # API only; no scheduler, network worker, registration, or delivery processes.
        clean_env = {k:v for k,v in os.environ.items()
                     if not k.startswith(("SITEGUARD_", "DISCORD_", "SMTP_"))}
        clean_env.update({
            "SITEGUARD_CUSTOMER_API":"1", "SITEGUARD_CUSTOMER_UI":"1",
            "SITEGUARD_PRIVATE_PILOT":"1", "SITEGUARD_CUSTOMER_AUDITS":"1",
            "SITEGUARD_CUSTOMER_DOMAINS":"1", "SITEGUARD_REGISTRATION":"0",
            "SITEGUARD_CUSTOMER_ORIGIN":origin, "SITEGUARD_ACCOUNTS_DB":db,
            "SITEGUARD_DB":str(d/"owner.db")})
        password = secrets.token_urlsafe(24)
        a = create_account(db, "browser-a@example.com", password)
        create_account(db, "browser-b@example.com", password)
        target = approve_target(db,a,"https://example.com")
        set_tier(db,a,"starter")
        server = subprocess.Popen([sys.executable,"-m","uvicorn","api:app","--host","127.0.0.1",
            "--port","18443","--ssl-certfile",str(d/"server.crt"),"--ssl-keyfile",str(d/"server.key"),
            "--no-access-log"], env=clean_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            ctx = ssl.create_default_context(cafile=str(d/"ca.crt"))
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                                  urllib.request.HTTPSHandler(context=ctx))
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("Loopback API exited")
                try:
                    with opener.open(origin+"/health", timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError("Loopback API did not become healthy")
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="chrome", args=["--disable-background-networking"])
                print("Chrome browser version:", browser.version, flush=True)
                def new_context():
                    context = browser.new_context(accept_downloads=True, service_workers="block")
                    context.route("**/*", lambda route: route.continue_()
                                  if route.request.url.startswith(origin+"/") else route.abort())
                    return context
                def sign_in(context,email):
                    page = context.new_page()
                    page.set_default_timeout(15000)
                    response = page.goto(origin+"/customer")
                    assert response.status == 200
                    assert response.headers["cache-control"] == "no-store"
                    expect(page.locator("#login")).to_be_visible()
                    page.locator("#email").fill(email)
                    page.locator("#password").fill(password)
                    page.get_by_role("button", name="Sign in", exact=True).click()
                    expect(page.locator("#workspace")).to_be_visible()
                    cookie = next(c for c in context.cookies() if c["name"] == "__Host-siteguard")
                    assert cookie["secure"] and cookie["httpOnly"] and cookie["sameSite"] == "Strict"
                    return page
                first = new_context()
                page = sign_in(first,"browser-a@example.com")
                expect(page.locator("#count")).to_have_text("0 / 1")
                # An unapproved URL must fail while there is still available capacity.
                page.locator("#url").fill("https://example.com/not-approved")
                with page.expect_response(lambda response: response.url == origin+"/api/customer/sites" and response.request.method == "POST") as denied:
                    page.get_by_role("button",name="Add website",exact=True).click()
                assert denied.value.status == 400
                assert denied.value.headers["cache-control"] == "no-store"
                expect(page.locator("#message")).to_have_text("Unable to add website. Check operator approval, the URL and your website allowance.")
                expect(page.locator("#count")).to_have_text("0 / 1")
                expect(page.locator("#sites article")).to_have_count(0)
                assert page.evaluate("fetch('/api/customer/sites').then(r => r.json())") == {"sites":[]}
                page.locator("#url").fill(target)
                page.get_by_role("button",name="Add website",exact=True).click()
                expect(page.locator("#sites article")).to_have_count(1)
                expect(page.locator("#count")).to_have_text("1 / 1")
                with closing(connect_sites(db)) as conn:
                    site_id, url = conn.execute("SELECT id,url FROM customer_sites WHERE account_id=?", (a,)).fetchone()
                assert url == target
                # Approve another distinct fixture so the limit test cannot fail merely for missing approval.
                second_target = approve_target(db,a,"https://example.com/second-approved")
                expect(page.get_by_role("button",name="Add website",exact=True)).to_be_disabled()
                result = page.evaluate("""async (url) => {
                    const r = await fetch('/api/customer/sites', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({url})});
                    return {status:r.status, cache:r.headers.get('cache-control')};
                }""",second_target)
                assert result == {"status":400,"cache":"no-store"}
                assert page.evaluate("fetch('/api/customer/sites').then(r => r.json())") == {"sites":[{"id":site_id,"url":target}]}
                expect(page.locator("#count")).to_have_text("1 / 1")
                configure_domain(db,a,site_id,"example.com")
                set_renewal_date(db,a,site_id,"2027-01-31")
                assert save_audit(db,a,site_id,url,{"state":"assessed","assessment":build_report("",{})["assessment"]})
                page.get_by_role("button",name="Refresh results").click()
                expect(page.get_by_text("Manually supplied renewal date (not registry verified): 2027-01-31")).to_be_visible()
                page.get_by_role("button",name="View recommendations").click()
                expect(page.get_by_role("heading",name="Website recommendations")).to_be_visible()
                with page.expect_download() as download:
                    page.get_by_role("link",name="Download latest report (.txt)").click()
                record = download.value
                assert record.suggested_filename == "siteguard-report.txt"
                download_text = record.path().read_text()
                assert download_text.startswith("Assessment time: ")
                assert download_text.split("\n", 1)[1] == render_text(build_report("",{}))
                second = new_context()
                other = sign_in(second,"browser-b@example.com")
                expect(other.locator("#sites article")).to_have_count(0)
                expect(other.get_by_text("No websites added yet.",exact=False)).to_be_visible()
                # The actual browser's distinct cookie is used, not an injected session.
                report_path = "/api/customer/sites/"+site_id+"/report/download"
                status = other.evaluate("(path) => fetch(path).then(r => r.status)",report_path)
                assert status == 404
                # Revocation applies even while the original account is signed in.
                report_endpoint = report_path.removesuffix("/download")
                assert page.evaluate("(path) => fetch(path, {cache:'no-store'}).then(r => r.status)",report_endpoint) == 200
                assert revoke_target(db,a,target)
                for path in (report_endpoint,report_path):
                    result = page.evaluate("""async (path) => {
                        const r = await fetch(path, {cache:'no-store'});
                        return {status:r.status, cache:r.headers.get('cache-control')};
                    }""",path)
                    assert result == {"status":404,"cache":"no-store"}
                page.get_by_role("button",name="Refresh results").click()
                expect(page.get_by_role("link",name="Download latest report (.txt)")).to_have_count(0)
                expect(page.locator("#workspace")).to_be_visible()
                page.get_by_role("button",name="View recommendations").click()
                expect(page.get_by_text("No website report available yet.",exact=False)).to_be_visible()
                expect(page.get_by_role("link",name="Download latest report (.txt)")).to_have_count(0)
                page.get_by_role("button",name="Sign out").click()
                expect(page.locator("#login")).to_be_visible()
                assert page.evaluate("fetch('/api/customer/sites').then(r => r.status)") == 401
                other.get_by_role("button",name="Sign out").click()
                expect(other.locator("#login")).to_be_visible()
                first.close()
                second.close()
                browser.close()
                print("PASS: HTTPS browser login; unapproved add denied; approved add; second approved add denied at allowance; domain; recommendations/download; separate account; active approval revocation; logout.", flush=True)
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
if __name__ == "__main__":
    main()
