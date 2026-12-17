import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from api import app

class CustomerAPITests(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            "SITEGUARD_CUSTOMER_API": "1",
            "SITEGUARD_REGISTRATION": "0",
            "SITEGUARD_CUSTOMER_ORIGIN": "https://siteguard.test",
            "SITEGUARD_ACCOUNTS_DB": str(Path(folder) / "accounts.db"),
        }):
            with TestClient(app, base_url="https://siteguard.test") as client:
                origin = {"Origin": "https://siteguard.test"}
                data = {"email": "test@example.com", "password": "long test password"}
                self.assertEqual(client.post("/api/customer/register", json=data, headers=origin).status_code, 403)
                with patch.dict(os.environ, {"SITEGUARD_REGISTRATION": "1"}):
                    self.assertEqual(client.post("/api/customer/register", json=data).status_code, 403)
                    self.assertEqual(client.post("/api/customer/register", json=data, headers=origin).status_code, 200)
                self.assertEqual(client.get("/api/customer/history").status_code, 401)
                response = client.post("/api/customer/login", json=data, headers=origin)
                self.assertEqual(response.status_code, 200)
                cookie = response.headers["set-cookie"].lower()
                for flag in ("secure", "httponly", "samesite=strict"):
                    self.assertIn(flag, cookie)
                self.assertEqual(client.get("/api/customer/history").json(), {"snapshots": []})
                self.assertEqual(client.post("/api/customer/logout", headers=origin).status_code, 200)
                self.assertEqual(client.get("/api/customer/history").status_code, 401)
                with patch.dict(os.environ, {"SITEGUARD_CUSTOMER_API": "0"}):
                    self.assertEqual(client.get("/api/customer/history").status_code, 404)

    def test_validation_does_not_echo_password(self):
        with patch.dict(os.environ, {"SITEGUARD_CUSTOMER_API": "1", "SITEGUARD_CUSTOMER_ORIGIN": "https://siteguard.test"}):
            with TestClient(app, base_url="https://siteguard.test") as client:
                for endpoint in ("login", "register"):
                    response = client.post("/api/customer/" + endpoint, json={"email": "test@example.com", "password": "secret123"}, headers={"Origin": "https://siteguard.test"})
                    self.assertEqual(response.status_code, 422)
                    self.assertEqual(response.json(), {"detail": "Invalid request"})
                    self.assertNotIn("secret123", response.text)
                    self.assertEqual(response.headers["cache-control"], "no-store")

    def test_customer_site_and_history_isolation(self):
        from accounts import create_account
        from workspaces import save_workspace_snapshot
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "accounts.db")
            with patch.dict(os.environ, {
                "SITEGUARD_CUSTOMER_API": "1", "SITEGUARD_REGISTRATION": "0",
                "SITEGUARD_CUSTOMER_ORIGIN": "https://siteguard.test",
                "SITEGUARD_ACCOUNTS_DB": path,
            }):
                origin = {"Origin": "https://siteguard.test"}
                password = "long test password"
                account_a = create_account(path, "a@example.com", password)
                create_account(path, "b@example.com", password)
                with TestClient(app, base_url="https://siteguard.test") as a, TestClient(app, base_url="https://siteguard.test") as b:
                    for client, email in ((a, "a@example.com"), (b, "b@example.com")):
                        self.assertEqual(client.post("/api/customer/login", json={"email": email, "password": password}, headers=origin).status_code, 200)
                    denied = a.post("/api/customer/sites", json={"url": "https://example.com"}, headers={"Origin": "https://untrusted.test"})
                    self.assertEqual(denied.status_code, 403)
                    self.assertEqual(denied.headers["cache-control"], "no-store")
                    added = a.post("/api/customer/sites", json={"url": "https://example.com"}, headers=origin)
                    self.assertEqual(added.status_code, 200)
                    self.assertEqual(added.headers["cache-control"], "no-store")
                    site_id = added.json()["id"]
                    self.assertEqual(a.get("/api/customer/sites").json()["sites"][0]["id"], site_id)
                    self.assertEqual(b.get("/api/customer/sites").json(), {"sites": []})
                    forbidden = b.delete("/api/customer/sites/" + site_id, headers=origin)
                    self.assertEqual(forbidden.status_code, 404)
                    self.assertEqual(forbidden.headers["cache-control"], "no-store")
                    report = {"checked_at": "2026-12-07T09:00:00+00:00", "results": [{"site_id": site_id, "healthy": True, "status": 200}]}
                    save_workspace_snapshot(path, account_a, report)
                    self.assertEqual(a.get("/api/customer/history").json(), {"snapshots": [report]})
                    self.assertEqual(b.get("/api/customer/history").json(), {"snapshots": []})
                    self.assertEqual(a.delete("/api/customer/sites/" + site_id, headers=origin).status_code, 200)
                    self.assertEqual(a.get("/api/customer/sites").json(), {"sites": []})
                    a.post("/api/customer/logout", headers=origin)
                    denied = a.get("/api/customer/history")
                    self.assertEqual(denied.status_code, 401)
                    self.assertEqual(denied.headers["cache-control"], "no-store")

    def test_audit_endpoint_private_gate_and_authentication(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            "SITEGUARD_CUSTOMER_API": "1",
            "SITEGUARD_PRIVATE_PILOT": "1",
            "SITEGUARD_CUSTOMER_AUDITS": "0",
            "SITEGUARD_ACCOUNTS_DB": str(Path(folder) / "accounts.db"),
        }):
            with TestClient(app, base_url="https://siteguard.test") as client:
                endpoint = "/api/customer/sites/test/audits"
                self.assertEqual(client.get(endpoint).status_code, 404)
                with patch.dict(os.environ, {"SITEGUARD_CUSTOMER_AUDITS": "1"}):
                    response = client.get(endpoint)
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.headers["cache-control"], "no-store")
                    with patch.dict(os.environ, {"SITEGUARD_PRIVATE_PILOT": "0"}):
                        self.assertEqual(client.get(endpoint).status_code, 404)

    def test_domain_isolation(self):
        from contextlib import closing
        from customer_sites import connect_sites
        from sessions import create_session
        from pilot_policy import approve_target, revoke_target
        from domain_monitor import configure_domain
        from domain_manual import set_renewal_date
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder)/"accounts.db")
            with patch.dict(os.environ, {"SITEGUARD_CUSTOMER_API":"1","SITEGUARD_PRIVATE_PILOT":"1","SITEGUARD_CUSTOMER_DOMAINS":"1","SITEGUARD_ACCOUNTS_DB":path}):
                with closing(connect_sites(path)) as db, db:
                    db.execute("INSERT INTO accounts VALUES ('a','a@example.com','disabled')")
                    db.execute("INSERT INTO accounts VALUES ('b','b@example.com','disabled')")
                    db.execute("INSERT INTO customer_sites VALUES ('s','a','https://example.com/')")
                approve_target(path,"a","https://example.com/")
                configure_domain(path,"a","s","example.com")
                set_renewal_date(path,"a","s","2027-01-31")
                endpoint="/api/customer/sites/s/domain"
                with TestClient(app,base_url="https://siteguard.test") as client:
                    self.assertEqual(client.get(endpoint).status_code,401)
                    client.cookies.set("__Host-siteguard",create_session(path,"b"))
                    self.assertEqual(client.get(endpoint).status_code,404)
                    client.cookies.set("__Host-siteguard",create_session(path,"a"))
                    response=client.get(endpoint)
                    self.assertEqual(response.status_code,200)
                    self.assertEqual(response.headers["cache-control"],"no-store")
                    self.assertEqual(response.json()["manual_renewal_date"],"2027-01-31")
                    self.assertEqual(response.json()["date_source"],"manual")
                    self.assertIsNone(response.json()["expires_at"])
                    with patch.dict(os.environ,{"SITEGUARD_CUSTOMER_DOMAINS":"0"}):
                        self.assertEqual(client.get(endpoint).status_code,404)
                    revoke_target(path,"a","https://example.com/")
                    self.assertEqual(client.get(endpoint).status_code,404)
