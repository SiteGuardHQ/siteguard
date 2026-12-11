import tempfile
import unittest
from pathlib import Path
from accounts import create_account
from sessions import create_session
from customer_sites import add_site, remove_site
from entitlements import set_tier

class EntitlementTests(unittest.TestCase):
    def test_limits_and_downgrade(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "accounts.db"
            account = create_account(path, "a@example.com", "long test password")
            token = create_session(path, account)
            set_tier(path, account, "starter")
            add_site(path, token, "https://example.com")
            with self.assertRaises(ValueError):
                add_site(path, token, "https://example.org")
            set_tier(path, account, "professional")
            second = add_site(path, token, "https://example.org")
            with self.assertRaises(ValueError):
                set_tier(path, account, "starter")
            remove_site(path, token, second)
            set_tier(path, account, "starter")
            with self.assertRaises(ValueError):
                set_tier(path, account, "agency")
            with self.assertRaises(ValueError):
                set_tier(path, "missing", "starter")
