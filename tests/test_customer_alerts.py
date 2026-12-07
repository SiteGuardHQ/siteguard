import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from api import app
from accounts import create_account
from sessions import create_session
from customer_sites import add_site, remove_site
from customer_worker import run_batch
from customer_alerts import list_alerts

class CustomerAlertTests(unittest.TestCase):
    def test_transitions_and_isolation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"accounts.db"
            a = create_session(path,create_account(path,"a@example.com","long test password"))
            b = create_session(path,create_account(path,"b@example.com","long test password"))
            site = add_site(path,a,"https://example.com")
            bad = {"status":503,"response_ms":20}
            good = {"status":200,"response_ms":20}
            missing = {"status":None,"response_ms":None}
            warning = {"status":"warning","expires_at":"2027-01-01T00:00:00+00:00","days_remaining":25}
            tls_error = {"status":"error","expires_at":None,"days_remaining":None}
            checked = 1800000000
            def check(result):
                nonlocal checked
                checked += 901
                with patch("customer_worker.time.time",return_value=checked):
                    self.assertEqual(run_batch(path,lambda url:result,require_approval=False),1)
            def kinds():
                return [alert["kind"] for alert in list_alerts(path,a)]
            # Sessions use real wall time outside the patched worker call.
            check(bad)
            check(missing)
            check(bad)
            self.assertEqual(kinds(),[])
            check(bad)
            check(bad)
            self.assertEqual(kinds(),["website_incident"])
            check(missing)
            self.assertEqual(kinds(),["website_incident"])
            check({**good,"certificate":warning})
            check({**good,"certificate":warning})
            self.assertEqual(kinds(),["ssl_expiring","website_recovered","website_incident"])
            check({**missing,"certificate":tls_error})
            check({**missing,"certificate":tls_error})
            check({**good,"certificate":warning})
            self.assertEqual(kinds()[:4],["tls_restored","website_recovered","website_incident","tls_failure"])
            self.assertEqual(list_alerts(path,b),[])
            with self.assertRaises(PermissionError):
                list_alerts(path,None)
            remove_site(path,a,site)
            self.assertEqual(list_alerts(path,a),[])

    def test_api_requires_session_and_is_scoped(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"accounts.db"
            a_id = create_account(path,"a@example.com","long test password")
            a = create_session(path,a_id)
            create_account(path,"b@example.com","long test password")
            add_site(path,a,"https://example.com")
            run_batch(path,lambda url:{"status":200,"response_ms":10,"certificate":{"status":"warning","expires_at":"2027-01-01T00:00:00+00:00","days_remaining":25}},require_approval=False)
            with patch.dict(os.environ,{"SITEGUARD_CUSTOMER_API":"1","SITEGUARD_ACCOUNTS_DB":str(path),"SITEGUARD_CUSTOMER_ORIGIN":"https://siteguard.test","SITEGUARD_REGISTRATION":"0"}):
                with TestClient(app,base_url="https://siteguard.test") as client:
                    self.assertEqual(client.get("/api/customer/alerts").status_code,401)
                    for email,expected in (("a@example.com",1),("b@example.com",0)):
                        response = client.post("/api/customer/login",json={"email":email,"password":"long test password"},headers={"Origin":"https://siteguard.test"})
                        self.assertEqual(response.status_code,200)
                        response = client.get("/api/customer/alerts")
                        self.assertEqual(response.status_code,200)
                        self.assertEqual(response.headers["cache-control"],"no-store")
                        self.assertEqual(len(response.json()["alerts"]),expected)
