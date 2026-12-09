import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from accounts import create_account
from sessions import create_session
from customer_sites import add_site
from pilot_policy import approve_target, revoke_target
from customer_audits import read_audits
from audit_scheduler import run_one

class AuditSchedulerTests(unittest.TestCase):
    def test_due_and_revoked(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"accounts.db"
            account = create_account(path,"a@example.com","long test password")
            token = create_session(path,account)
            url = approve_target(path,account,"https://example.com")
            site = add_site(path,token,url,require_approval=True)
            collector = Mock(return_value={"state":"unavailable"})
            self.assertTrue(run_one(path,collector))
            self.assertFalse(run_one(path,collector))
            collector.assert_called_once_with(url)
            self.assertEqual(len(read_audits(path,token,site)),1)
            other = approve_target(path,account,"https://example.org")
            add_site(path,token,other,require_approval=True)
            def revoked(url):
                revoke_target(path,account,url)
                return {"state":"unavailable"}
            self.assertFalse(run_one(path,revoked))
            self.assertFalse(run_one(path,collector))
