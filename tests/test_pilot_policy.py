import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient
from api import app
from accounts import create_account
from sessions import create_session
from customer_sites import add_site
from customer_worker import run_batch
from workspaces import read_workspace_history
from pilot_policy import approve_target, revoke_target

class PilotPolicyTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"accounts.db"
        self.a = create_account(self.path,"a@example.com","long test password")
        self.b = create_account(self.path,"b@example.com","long test password")
        self.token = create_session(self.path,self.a)
        self.other = create_session(self.path,self.b)

    def test_exact_url_and_account(self):
        self.assertEqual(approve_target(self.path,self.a,"https://example.com"),"https://example.com/")
        for token,url in ((self.other,"https://example.com"),(self.token,"http://example.com"),(self.token,"https://example.com/other"),(self.token,"https://example.com/?key=secret")):
            with self.subTest(url=url), self.assertRaises(ValueError):
                add_site(self.path,token,url,require_approval=True)
        self.assertTrue(add_site(self.path,self.token,"https://example.com",require_approval=True))
        with self.assertRaises(ValueError):
            approve_target(self.path,self.a,"https://example.com/?secret=x")

    def test_worker_skips_unapproved_and_revoked(self):
        # Simulate inventory created before pilot approval enforcement.
        add_site(self.path,self.token,"https://example.com")
        add_site(self.path,self.other,"https://example.com")
        checker = Mock(return_value={"status":200,"response_ms":12})
        self.assertEqual(run_batch(self.path,checker),0)
        checker.assert_not_called()
        approve_target(self.path,self.a,"https://example.com")
        self.assertEqual(run_batch(self.path,checker),1)
        checker.assert_called_once_with("https://example.com/")
        self.assertEqual(len(read_workspace_history(self.path,self.token)),1)
        self.assertEqual(read_workspace_history(self.path,self.other),[])
        revoke_target(self.path,self.a,"https://example.com")
        with patch("customer_worker.time.time",return_value=2000000000):
            self.assertEqual(run_batch(self.path,checker),0)
        self.assertEqual(checker.call_count,1)

    def test_revocation_during_check_discards_result(self):
        approve_target(self.path,self.a,"https://example.com")
        add_site(self.path,self.token,"https://example.com",require_approval=True)
        def checker(url):
            revoke_target(self.path,self.a,url)
            return {"status":200,"response_ms":12}
        self.assertEqual(run_batch(self.path,checker),1)
        self.assertEqual(read_workspace_history(self.path,self.token),[])

    def test_caps_and_idempotent_approval(self):
        accounts = [self.a,self.b]+[create_account(self.path,f"pilot{i}@example.com","long test password") for i in range(4)]
        for account in accounts[:5]:
            for i in range(5):
                approve_target(self.path,account,f"https://example.com/{i}")
            self.assertEqual(approve_target(self.path,account,"https://example.com/0"),"https://example.com/0")
            with self.assertRaises(ValueError):
                approve_target(self.path,account,"https://example.com/extra")
        with self.assertRaises(ValueError):
            approve_target(self.path,accounts[5],"https://example.org")
        for i in range(5):
            revoke_target(self.path,self.a,f"https://example.com/{i}")
        self.assertEqual(approve_target(self.path,accounts[5],"https://example.org"),"https://example.org/")

    def test_private_pilot_api(self):
        approve_target(self.path,self.a,"https://example.com")
        with patch.dict(os.environ,{"SITEGUARD_CUSTOMER_API":"1","SITEGUARD_PRIVATE_PILOT":"1","SITEGUARD_REGISTRATION":"1","SITEGUARD_CUSTOMER_ORIGIN":"https://siteguard.test","SITEGUARD_ACCOUNTS_DB":str(self.path)}):
            with TestClient(app,base_url="https://siteguard.test") as a, TestClient(app,base_url="https://siteguard.test") as b:
                origin = {"Origin":"https://siteguard.test"}
                self.assertEqual(a.post("/api/customer/register",json={"email":"new@example.com","password":"long test password"},headers=origin).status_code,403)
                for client,email in ((a,"a@example.com"),(b,"b@example.com")):
                    self.assertEqual(client.post("/api/customer/login",json={"email":email,"password":"long test password"},headers=origin).status_code,200)
                self.assertEqual(a.post("/api/customer/sites",json={"url":"https://example.com/other"},headers=origin).status_code,400)
                self.assertEqual(b.post("/api/customer/sites",json={"url":"https://example.com"},headers=origin).status_code,400)
                self.assertEqual(a.post("/api/customer/sites",json={"url":"https://example.com"},headers=origin).status_code,200)
                self.assertEqual(b.get("/api/customer/sites").json(),{"sites":[]})
