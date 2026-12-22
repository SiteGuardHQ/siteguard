import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from api import app
from accounts import create_account
from sessions import create_session, revoke_session
from customer_sites import add_site
from customer_audits import save_audit
from pilot_policy import approve_target, revoke_target
from website_audit import assess

class ReportIsolationTests(unittest.TestCase):
    def test_report_and_download_isolation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "accounts.db")
            with patch.dict(os.environ, {
                "SITEGUARD_CUSTOMER_API": "1",
                "SITEGUARD_CUSTOMER_AUDITS": "1",
                "SITEGUARD_PRIVATE_PILOT": "1",
                "SITEGUARD_ACCOUNTS_DB": path,
            }):
                account = create_account(path, "a@example.com", "long test password")
                other = create_account(path, "b@example.com", "long test password")
                token = create_session(path, account)
                other_token = create_session(path, other)
                url = approve_target(path, account, "https://example.com")
                site = add_site(path, token, url, require_approval=True)
                assessment = assess("<head><title>PRIVATE_SENTINEL</title></head>", {})
                self.assertTrue(save_audit(path, account, site, url, {"state": "assessed", "assessment": assessment}))
                endpoint = "/api/customer/sites/" + site + "/report"
                with TestClient(app, base_url="https://siteguard.test") as client:
                    for suffix in ("", "/download"):
                        target = endpoint + suffix
                        client.cookies.clear()
                        self.assertEqual(client.get(target).status_code, 401)
                        client.cookies.set("__Host-siteguard", other_token)
                        denied = client.get(target)
                        self.assertEqual(denied.status_code, 404)
                        self.assertEqual(denied.headers["cache-control"], "no-store")
                        client.cookies.set("__Host-siteguard", token)
                        allowed = client.get(target)
                        self.assertEqual(allowed.status_code, 200)
                        self.assertEqual(allowed.headers["cache-control"], "no-store")
                        self.assertNotIn("PRIVATE_SENTINEL", allowed.text)
                        self.assertIn("Add a relevant meta description.", allowed.text)
                    revoke_target(path, account, url)
                    for suffix in ("", "/download"):
                        self.assertEqual(client.get(endpoint + suffix).status_code, 404)
                    revoke_session(path, token)
                    for suffix in ("", "/download"):
                        self.assertEqual(client.get(endpoint + suffix).status_code, 401)
