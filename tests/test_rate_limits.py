import tempfile
import unittest
from pathlib import Path
from rate_limits import allow_attempt

class RateLimitTests(unittest.TestCase):
    def test_limits(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "accounts.db"
            for _ in range(5):
                self.assertTrue(allow_attempt(path, "login", "a@example.com", 100))
            self.assertFalse(allow_attempt(path, "login", " A@example.com ", 100))
            self.assertTrue(allow_attempt(path, "login", "b@example.com", 100))
            self.assertTrue(allow_attempt(path, "login", "a@example.com", 900))
            for i in range(15):
                self.assertTrue(allow_attempt(path, "register", f"{i}@example.com", 900))
            self.assertFalse(allow_attempt(path, "register", "new@example.com", 900))
