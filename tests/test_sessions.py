import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from accounts import create_account
from sessions import create_session, session_account, revoke_session, SESSION_SECONDS, connect_sessions
from contextlib import closing

class SessionTests(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "accounts.db"
            account = create_account(path, "test@example.com", "long test password")
            with patch("sessions.time.time", return_value=1000):
                token = create_session(path, account)
                self.assertEqual(session_account(path, token), account)
                self.assertIsNone(session_account(path, "x"*43))
                with closing(connect_sessions(path)) as db:
                    self.assertNotEqual(db.execute("SELECT digest FROM sessions").fetchone()[0], token)
            with patch("sessions.time.time", return_value=1000+SESSION_SECONDS):
                self.assertIsNone(session_account(path, token))
                second = create_session(path, account)
                revoke_session(path, second)
                self.assertIsNone(session_account(path, second))
