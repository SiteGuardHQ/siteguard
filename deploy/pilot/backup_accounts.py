"""Create a private, verified SQLite backup; never restore or prune automatically."""
import argparse
import os
import sqlite3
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
    fd, name = tempfile.mkstemp(prefix=".accounts-", suffix=".db", dir=destination)
    os.close(fd)
    temporary = Path(name)
    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=5)) as live:
            with closing(sqlite3.connect(temporary)) as snapshot:
                live.backup(snapshot)
                if snapshot.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise RuntimeError("Backup integrity check failed")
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
