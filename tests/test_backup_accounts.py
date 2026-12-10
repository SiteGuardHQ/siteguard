import importlib.util
import fcntl
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from contextlib import closing

spec = importlib.util.spec_from_file_location(
    "backup_accounts", Path(__file__).resolve().parents[1] / "deploy/pilot/backup_accounts.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class BackupTests(unittest.TestCase):
    def test_snapshot_and_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "live.db"
            dest = root / "backups"
            dest.mkdir(mode=0o700)
            with closing(sqlite3.connect(source)) as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("CREATE TABLE records (value TEXT)")
                db.execute("INSERT INTO records VALUES ('sample')")
                db.commit()
                first = module.backup(source, dest)
                db.execute("INSERT INTO records VALUES ('later')")
                db.commit()
                second = module.backup(source, dest)
                self.assertNotEqual(first, second)
                self.assertEqual(first.stat().st_mode & 0o777, 0o600)
                with closing(sqlite3.connect(first)) as restored:
                    self.assertEqual(restored.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
                    self.assertEqual(restored.execute("SELECT value FROM records").fetchall(), [("sample",)])
                with closing(sqlite3.connect(second)) as restored:
                    self.assertEqual(restored.execute("SELECT count(*) FROM records").fetchone(), (2,))
                self.assertEqual(db.execute("SELECT count(*) FROM records").fetchone(), (2,))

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
            with closing(sqlite3.connect(source)) as db:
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
            with closing(sqlite3.connect(source)) as db:
                db.execute("CREATE TABLE records (value TEXT)")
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
