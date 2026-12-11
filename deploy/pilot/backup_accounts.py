"""Create a private, verified SQLite backup; never restore or prune automatically."""
import argparse
import fcntl
import stat as statmod
import os
import sqlite3
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from contextlib import closing


def backup(source, destination):
    source = Path(source).resolve(strict=True)
    destination = Path(destination).resolve(strict=True)
    if not source.is_file() or not destination.is_dir():
        raise ValueError("Expected database file and existing backup directory")
    stat = destination.stat()
    if stat.st_uid != os.geteuid() or stat.st_mode & 0o077:
        raise PermissionError("Backup directory must be private and owned by operator")
    lock_fd = os.open(destination / ".backup.lock",
                      os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(lock_fd)
        if (not statmod.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o077 or info.st_nlink != 1):
            raise PermissionError("Unsafe backup lock")
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Backup already running") from None
        return _snapshot(source, destination)
    finally:
        os.close(lock_fd)


def _snapshot(source, destination):
    # Conservative preflight; concurrent database growth can still exhaust disk.
    wal = source.with_name(source.name + "-wal")
    estimated = source.stat().st_size + (wal.stat().st_size if wal.exists() else 0)
    if shutil.disk_usage(destination).free < 1024**3 + 2 * estimated:
        raise RuntimeError("Insufficient free space for backup")
    fd, name = tempfile.mkstemp(prefix=".accounts-", suffix=".db", dir=destination)
    os.close(fd)
    temporary = Path(name)
    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=5)) as live:
            with closing(sqlite3.connect(temporary)) as snapshot:
                live.backup(snapshot)
                if snapshot.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise RuntimeError("Backup integrity check failed")
                if snapshot.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise RuntimeError("Backup foreign-key check failed")
                columns = {row[1] for row in snapshot.execute("PRAGMA main.table_info(accounts)")}
                accounts_table = snapshot.execute(
                    "SELECT 1 FROM main.sqlite_schema WHERE type = 'table' AND name = 'accounts'"
                ).fetchone()
                if not accounts_table or not {"id", "email", "password_hash"} <= columns:
                    raise ValueError("Expected a SiteGuard customer accounts database")
        with temporary.open("rb") as handle:
            os.fsync(handle.fileno())
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        final = destination / ("accounts-" + stamp + ".db")
        os.link(temporary, final)
        directory_fd = os.open(destination, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        return final
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    args = parser.parse_args()
    os.umask(0o077)
    print(backup(args.source, args.destination))
