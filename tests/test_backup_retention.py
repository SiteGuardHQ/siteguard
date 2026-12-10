import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "backup_retention", Path(__file__).resolve().parents[1] /
    "deploy/pilot/backup_retention.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class RetentionTests(unittest.TestCase):
    def test_order_and_no_deletion(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            names = [f"accounts-202612{day:02d}T030000.000000Z.db"
                     for day in range(1, 21)]
            for name in reversed(names):
                path = root / name
                path.write_bytes(b"sample")
                path.chmod(0o600)
            result = module.plan(root)
            self.assertEqual(result["keep"], names[6:][::-1])
            self.assertEqual(result["review_only"], names[:6][::-1])
            self.assertEqual(result["potential_reclaim_bytes"], 36)
            self.assertEqual(sorted(p.name for p in root.iterdir()), names)

    def test_ignore_unsafe_and_unknown_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manual = root / "manual.db"
            manual.write_bytes(b"preserve")
            link = root / "accounts-20261201T030000.000000Z.db"
            link.symlink_to(manual)
            invalid = root / "accounts-20261301T030000.000000Z.db"
            invalid.write_bytes(b"sample")
            invalid.chmod(0o600)
            public = root / "accounts-20261202T030000.000000Z.db"
            public.write_bytes(b"sample")
            public.chmod(0o644)
            result = module.plan(root)
            self.assertEqual(result["keep"], [])
            self.assertEqual(result["review_only"], [])
            self.assertEqual(result["ignored"], sorted(p.name for p in root.iterdir()))
            self.assertEqual(manual.read_bytes(), b"preserve")

    def test_minimum_and_private_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                module.plan(root, 1)
            root.chmod(0o755)
            with self.assertRaises(PermissionError):
                module.plan(root)
