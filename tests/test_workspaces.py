import tempfile
import unittest
from pathlib import Path
from accounts import create_account
from sessions import create_session, revoke_session
from workspaces import save_workspace_snapshot, read_workspace_history

class WorkspaceTests(unittest.TestCase):
    def test_isolation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "accounts.db"
            a = create_account(path, "a@example.com", "long test password")
            b = create_account(path, "b@example.com", "long test password")
            ta, tb = create_session(path, a), create_session(path, b)
            self.assertEqual(read_workspace_history(path, ta), [])
            save_workspace_snapshot(path, a, {"results": [{"url": "https://a.example.com"}]})
            save_workspace_snapshot(path, b, {"results": [{"url": "https://b.example.com"}]})
            self.assertEqual(read_workspace_history(path, ta), [{"results": [{"url": "https://a.example.com"}]}])
            self.assertEqual(read_workspace_history(path, tb), [{"results": [{"url": "https://b.example.com"}]}])
            with self.assertRaises(PermissionError):
                read_workspace_history(path, "x"*43)
            revoke_session(path, ta)
            with self.assertRaises(PermissionError):
                read_workspace_history(path, ta)
            with self.assertRaises(ValueError):
                read_workspace_history(path, tb, 501)
