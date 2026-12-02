import tempfile
import unittest
from pathlib import Path
from accounts import create_account
from sessions import create_session
from customer_sites import add_site
from customer_worker import run_batch
from workspaces import read_workspace_history

class WorkerTests(unittest.TestCase):
    def test_batch(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"accounts.db"
            a = create_session(path, create_account(path,"a@example.com","long test password"))
            b = create_session(path, create_account(path,"b@example.com","long test password"))
            add_site(path,a,"https://example.com")
            add_site(path,b,"https://example.org")
            def checker(url):
                if "example.org" in url:
                    raise OSError("network error")
                return {"healthy":True,"status":200,"response_ms":10}
            self.assertEqual(run_batch(path,checker),2)
            self.assertEqual(run_batch(path,checker),0)
            self.assertTrue(read_workspace_history(path,a)[0]["results"][0]["healthy"])
            self.assertFalse(read_workspace_history(path,b)[0]["results"][0]["healthy"])
