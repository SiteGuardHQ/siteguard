import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from datetime import datetime
from customer_audits import CHECKS, DISCOVERY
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

    def test_retry_and_success_intervals(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"accounts.db"
            account = create_account(path,"a@example.com","long test password")
            token = create_session(path,account)
            url = approve_target(path,account,"https://example.com")
            site = add_site(path,token,url,require_approval=True)
            collector = Mock(return_value={"state":"unavailable"})
            self.assertTrue(run_one(path,collector))
            stamp = int(datetime.fromisoformat(read_audits(path,token,site)[0]["checked_at"]).timestamp())
            with patch("audit_scheduler.time.time", return_value=stamp+86399):
                self.assertFalse(run_one(path,collector))
            collector.return_value = {"state":"assessed","assessment":{
                "checks":dict.fromkeys(CHECKS,True),
                "discovery":dict.fromkeys(DISCOVERY,False)}}
            with patch("audit_scheduler.time.time", return_value=stamp+86400):
                self.assertTrue(run_one(path,collector))
            stamp = int(datetime.fromisoformat(read_audits(path,token,site)[0]["checked_at"]).timestamp())
            with patch("audit_scheduler.time.time", return_value=stamp+604799):
                self.assertFalse(run_one(path,collector))
            with patch("audit_scheduler.time.time", return_value=stamp+604800):
                self.assertTrue(run_one(path,collector))
            self.assertEqual(collector.call_count,3)
