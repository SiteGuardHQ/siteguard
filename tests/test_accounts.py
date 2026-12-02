import sqlite3
import tempfile
import unittest
from pathlib import Path
from accounts import create_account, authenticate, hash_password, verify_password

class AccountTests(unittest.TestCase):
    def test_hashing(self):
        password = "a long test password"
        first = hash_password(password)
        self.assertNotEqual(first, hash_password(password))
        self.assertTrue(verify_password(password, first))
        self.assertFalse(verify_password("incorrect password", first))
        self.assertFalse(verify_password(password, "malformed"))
        with self.assertRaises(ValueError):
            hash_password("short")

    def test_account_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "accounts.db"
            account = create_account(path, "Test@example.com", "a long test password")
            self.assertEqual(authenticate(path, "test@example.com", "a long test password"), account)
            self.assertIsNone(authenticate(path, "test@example.com", "incorrect password"))
            self.assertIsNone(authenticate(path, "other@example.com", "a long test password"))
            with self.assertRaises(sqlite3.IntegrityError):
                create_account(path, "TEST@example.com", "another test password")
