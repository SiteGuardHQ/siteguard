import hashlib
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from accounts import create_account, authenticate
from sessions import create_session, session_account, connect_sessions
from account_recovery import issue_token, verify_email, email_verified, reset_password

class AccountRecoveryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"accounts.db"
        self.account = create_account(self.path,"pilot@example.com","original password 123")
        self.other = create_account(self.path,"other@example.com","other password 123")

    def test_verify_once_and_hash_only(self):
        self.assertFalse(email_verified(self.path,self.account))
        with self.assertRaises(ValueError):
            issue_token(self.path,self.account,"reset")
        token = issue_token(self.path,self.account,"verify")
        with closing(connect_sessions(self.path)) as db:
            digest = db.execute("SELECT digest FROM account_recovery_tokens").fetchone()[0]
            self.assertEqual(digest,hashlib.sha256(token.encode()).hexdigest())
            self.assertNotEqual(digest,token)
        with self.assertRaises(ValueError):
            reset_password(self.path,token,"replacement password 123")
        self.assertEqual(verify_email(self.path,token),self.account)
        self.assertTrue(email_verified(self.path,self.account))
        self.assertFalse(email_verified(self.path,self.other))
        with self.assertRaises(ValueError):
            verify_email(self.path,token)

    def test_expiration_and_replacement(self):
        with patch("account_recovery.time.time",return_value=100000):
            first = issue_token(self.path,self.account,"verify")
            second = issue_token(self.path,self.account,"verify")
            with self.assertRaises(ValueError):
                verify_email(self.path,first)
        with patch("account_recovery.time.time",return_value=186400):
            with self.assertRaises(ValueError):
                verify_email(self.path,second)
        token = issue_token(self.path,self.account,"verify")
        verify_email(self.path,token)
        with patch("account_recovery.time.time",return_value=200000):
            reset = issue_token(self.path,self.account,"reset")
        with patch("account_recovery.time.time",return_value=201800):
            with self.assertRaises(ValueError):
                reset_password(self.path,reset,"replacement password 123")

    def test_reset_revokes_sessions_and_tokens(self):
        verify_email(self.path,issue_token(self.path,self.account,"verify"))
        first = create_session(self.path,self.account)
        second = create_session(self.path,self.account)
        unrelated = create_session(self.path,self.other)
        token = issue_token(self.path,self.account,"reset")
        extra = issue_token(self.path,self.account,"verify")
        with self.assertRaises(ValueError):
            reset_password(self.path,token,"short")
        self.assertEqual(reset_password(self.path,token,"replacement password 123"),self.account)
        self.assertIsNone(authenticate(self.path,"pilot@example.com","original password 123"))
        self.assertEqual(authenticate(self.path,"pilot@example.com","replacement password 123"),self.account)
        self.assertIsNone(session_account(self.path,first))
        self.assertIsNone(session_account(self.path,second))
        self.assertEqual(session_account(self.path,unrelated),self.other)
        for operation in (lambda:reset_password(self.path,token,"another password 123"),lambda:verify_email(self.path,extra)):
            with self.assertRaises(ValueError):
                operation()

    def test_email_change_invalidates_verification(self):
        verify_email(self.path,issue_token(self.path,self.account,"verify"))
        reset = issue_token(self.path,self.account,"reset")
        with closing(connect_sessions(self.path)) as db, db:
            db.execute("UPDATE accounts SET email=? WHERE id=?",("changed@example.com",self.account))
        self.assertFalse(email_verified(self.path,self.account))
        with self.assertRaises(ValueError):
            reset_password(self.path,reset,"replacement password 123")
        with self.assertRaises(ValueError):
            issue_token(self.path,self.account,"reset")
