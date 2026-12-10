import importlib.util
import fcntl
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from contextlib import closing

from accounts import connect_accounts
from database import save_snapshot

HELPER = Path(__file__).resolve().parents[1] / "deploy/pilot/backup_accounts.py"

spec = importlib.util.spec_from_file_location(
    "backup_accounts", HELPER)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class BackupTests(unittest.TestCase):
    def test_snapshot_and_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "live.db"
            dest = root / "backups"
            dest.mkdir(mode=0o700)
            with closing(connect_accounts(source)) as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("INSERT INTO accounts VALUES (?, ?, ?)", ("a", "a@example.test", "sample"))
                db.commit()
                first = module.backup(source, dest)
                db.execute("INSERT INTO accounts VALUES (?, ?, ?)", ("b", "b@example.test", "later"))
                db.commit()
                second = module.backup(source, dest)
                self.assertNotEqual(first, second)
                self.assertEqual(first.stat().st_mode & 0o777, 0o600)
                with closing(sqlite3.connect(first)) as restored:
                    self.assertEqual(restored.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
                    self.assertEqual(restored.execute("SELECT password_hash FROM accounts").fetchall(), [("sample",)])
                with closing(sqlite3.connect(second)) as restored:
                    self.assertEqual(restored.execute("SELECT count(*) FROM accounts").fetchone(), (2,))
                self.assertEqual(db.execute("SELECT count(*) FROM accounts").fetchone(), (2,))

    def test_cli_accepts_initialized_empty_accounts_database(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "accounts.db"
            dest = root / "backups"
            dest.mkdir(mode=0o700)
            with closing(connect_accounts(source)):
                pass
            result = subprocess.run(
                [sys.executable, str(HELPER), str(source), str(dest)],
                capture_output=True, text=True, timeout=10, check=True,
            )
            final = Path(result.stdout.strip())
            self.assertCountEqual(dest.iterdir(), [dest / ".backup.lock", final])
            self.assertEqual(final.stat().st_mode & 0o777, 0o600)
            with closing(sqlite3.connect(final)) as restored:
                self.assertEqual(restored.execute("SELECT count(*) FROM accounts").fetchone(), (0,))

    def test_cli_rejects_owner_snapshots_database(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "owner.db"
            dest = root / "backups"
            dest.mkdir(mode=0o700)
            save_snapshot(source, {"checked_at": "2026-12-09", "results": []})
            result = subprocess.run(
                [sys.executable, str(HELPER), str(source), str(dest)],
                capture_output=True, text=True, timeout=10,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Expected a SiteGuard customer accounts database", result.stderr)
            self.assertEqual(list(dest.iterdir()), [dest / ".backup.lock"])
            with closing(sqlite3.connect(source)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM snapshots").fetchone(), (1,))

    def test_rejects_incomplete_accounts_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "incomplete.db"
            dest = root / "backups"
            dest.mkdir(mode=0o700)
            with closing(sqlite3.connect(source)) as db:
                db.execute("CREATE TABLE accounts (id TEXT PRIMARY KEY)")
            with self.assertRaisesRegex(ValueError, "Expected a SiteGuard customer accounts database"):
                module.backup(source, dest)
            self.assertEqual(list(dest.iterdir()), [dest / ".backup.lock"])

    def test_reject_public_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "live.db"
            with closing(sqlite3.connect(source)) as db:
                db.execute("CREATE TABLE records (value TEXT)")
            dest = root / "backups"
            dest.mkdir()
            dest.chmod(0o755)
            with self.assertRaises(PermissionError):
                module.backup(source, dest)
            self.assertEqual([p for p in dest.iterdir() if p.name != '.backup.lock'], [])

    def test_invalid_database(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "invalid.db"
            source.write_bytes(b"not a database")
            dest = root / "backups"
            dest.mkdir(mode=0o700)
            with self.assertRaises(sqlite3.DatabaseError):
                module.backup(source, dest)
            self.assertEqual([p for p in dest.iterdir() if p.name != '.backup.lock'], [])

    def test_low_disk_preserves_existing_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "live.db"
            dest = root / "backups"
            dest.mkdir(mode=0o700)
            with closing(sqlite3.connect(source)) as db:
                db.execute("CREATE TABLE records (value TEXT)")
            existing = dest / "manual.db"
            existing.write_bytes(b"preserve")
            with patch.object(module.shutil, "disk_usage", return_value=SimpleNamespace(free=0)):
                with self.assertRaisesRegex(RuntimeError, "Insufficient free space"):
                    module.backup(source, dest)
            self.assertEqual([p for p in dest.iterdir() if p.name != '.backup.lock'], [existing])
            self.assertEqual(existing.read_bytes(), b"preserve")

    def test_invalid_foreign_keys_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "live.db"
            dest = root / "backups"
            dest.mkdir(mode=0o700)
            with closing(connect_accounts(source)) as db:
                db.execute("PRAGMA foreign_keys=OFF")
                db.execute("CREATE TABLE parent (id INTEGER PRIMARY KEY)")
                db.execute("CREATE TABLE child (parent_id INTEGER REFERENCES parent(id))")
                db.execute("INSERT INTO child VALUES (99)")
                db.commit()
            with self.assertRaisesRegex(RuntimeError, "foreign-key"):
                module.backup(source, dest)
            self.assertEqual([p for p in dest.iterdir() if p.name != '.backup.lock'], [])

    def test_concurrent_backup_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "live.db"
            dest = root / "backups"
            dest.mkdir(mode=0o700)
            with closing(connect_accounts(source)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM accounts").fetchone(), (0,))
            lock = dest / ".backup.lock"
            lock.touch(mode=0o600)
            with lock.open("r+b") as handle:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with self.assertRaisesRegex(RuntimeError, "Backup already running"):
                    module.backup(source, dest)
                self.assertEqual(list(dest.iterdir()), [lock])
            self.assertTrue(module.backup(source, dest).is_file())

    def test_unsafe_lock_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "live.db"
            dest = root / "backups"
            dest.mkdir(mode=0o700)
            with closing(sqlite3.connect(source)) as db:
                db.execute("CREATE TABLE records (value TEXT)")
            target = root / "preserve"
            target.write_bytes(b"unchanged")
            lock = dest / ".backup.lock"
            lock.symlink_to(target)
            with self.assertRaises(OSError):
                module.backup(source, dest)
            self.assertEqual(target.read_bytes(), b"unchanged")
            self.assertEqual(list(dest.iterdir()), [lock])
