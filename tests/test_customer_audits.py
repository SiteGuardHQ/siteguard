import tempfile
import unittest
from pathlib import Path
from accounts import create_account
from sessions import create_session
from customer_sites import add_site, remove_site
from pilot_policy import approve_target, revoke_target
from customer_audits import save_audit, read_audits, clean_result, HISTORY_LIMIT

class CustomerAuditTests(unittest.TestCase):
    def test_history_isolation_and_retention(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"accounts.db"
            account = create_account(path,"a@example.com","long test password")
            a = create_session(path,account)
            b = create_session(path,create_account(path,"b@example.com","long test password"))
            url = approve_target(path,account,"https://example.com")
            site = add_site(path,a,url,require_approval=True)
            for _ in range(HISTORY_LIMIT+1):
                self.assertTrue(save_audit(path,account,site,url,{"state":"unavailable","secret":"discard"}))
            self.assertEqual(len(read_audits(path,a,site)),HISTORY_LIMIT)
            self.assertNotIn("secret",read_audits(path,a,site)[0])
            self.assertEqual(read_audits(path,b,site),[])
            with self.assertRaises(PermissionError):
                read_audits(path,None,site)
            revoke_target(path,account,url)
            self.assertFalse(save_audit(path,account,site,url,{"state":"unavailable"}))
            self.assertEqual(read_audits(path,a,site),[])
            remove_site(path,a,site)
            self.assertFalse(save_audit(path,account,site,url,{"state":"unavailable"}))

    def test_invalid_assessment(self):
        with self.assertRaises(ValueError):
            clean_result({"state":"assessed","assessment":{}})
