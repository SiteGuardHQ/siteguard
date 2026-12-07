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
            self.assertEqual(run_batch(path,checker,require_approval=False),2)
            self.assertEqual(run_batch(path,checker,require_approval=False),0)
            self.assertTrue(read_workspace_history(path,a)[0]["results"][0]["healthy"])
            self.assertFalse(read_workspace_history(path,b)[0]["results"][0]["healthy"])

    def test_fair_batch_and_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"accounts.db"
            a = create_session(path, create_account(path,"a@example.com","long test password"))
            b = create_session(path, create_account(path,"b@example.com","long test password"))
            for i in range(5):
                add_site(path,a,f"https://example.com/{i}")
            add_site(path,b,"https://example.org")
            seen = []
            def checker(url):
                seen.append(url)
                return {"status":200,"response_ms":10}
            self.assertEqual(run_batch(path,checker,limit=2,require_approval=False),2)
            self.assertEqual(sum("example.org" in url for url in seen),1)
            self.assertEqual(run_batch(path,checker,require_approval=False),4)
            self.assertEqual(run_batch(path,checker,require_approval=False),0)
            for invalid in (0,6,True,2.5):
                with self.assertRaises(ValueError):
                    run_batch(path,checker,limit=invalid,require_approval=False)

    def test_overlapping_worker_skipped(self):
        import fcntl
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"accounts.db"
            checker = Mock()
            with open(str(path)+".worker.lock","w") as lock:
                fcntl.flock(lock,fcntl.LOCK_EX)
                self.assertEqual(run_batch(path,checker,require_approval=False),0)
            checker.assert_not_called()

    def test_budget_and_removed_site(self):
        from unittest.mock import patch
        from customer_sites import remove_site
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"accounts.db"
            token = create_session(path,create_account(path,"a@example.com","long test password"))
            site_id = add_site(path,token,"https://example.com")
            def checker(url):
                remove_site(path,token,site_id)
                return {"status":200,"response_ms":10}
            with patch("customer_worker.time.monotonic",side_effect=[0,41]):
                self.assertEqual(run_batch(path,checker,require_approval=False),0)
            self.assertEqual(run_batch(path,checker,require_approval=False),1)
            self.assertEqual(read_workspace_history(path,token),[])
