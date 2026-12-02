import tempfile
import unittest
from pathlib import Path
from database import save_snapshot, snapshots

class DatabaseTests(unittest.TestCase):
    def test_empty_and_ordered_history(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.db"
            self.assertEqual(snapshots(path), [])
            first = {"checked_at": "2026-01-01", "results": []}
            second = {"checked_at": "2026-01-02", "results": []}
            save_snapshot(path, first)
            save_snapshot(path, second)
            self.assertEqual(snapshots(path), [second, first])
            self.assertEqual(snapshots(path, 1), [second])
