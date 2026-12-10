"""Read-only retention proposal for a dedicated scheduled backup directory."""
import argparse
import json
import os
import re
import stat
from datetime import datetime
from pathlib import Path

PATTERN = re.compile(r"accounts-([0-9]{8}T[0-9]{6}\.[0-9]{6}Z)\.db")


def plan(directory, keep=14):
    if not isinstance(keep, int) or isinstance(keep, bool) or keep < 2:
        raise ValueError("Retain at least two snapshots")
    directory = Path(directory)
    info = directory.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_mode & 0o077):
        raise PermissionError("Expected private scheduled backup directory")
    candidates = []
    ignored = []
    for entry in directory.iterdir():
        match = PATTERN.fullmatch(entry.name)
        info = entry.lstat()
        if (not match or not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.geteuid() or info.st_mode & 0o077
                or info.st_nlink != 1 or info.st_size == 0):
            ignored.append(entry.name)
            continue
        try:
            stamp = datetime.strptime(match.group(1), "%Y%m%dT%H%M%S.%fZ")
        except ValueError:
            ignored.append(entry.name)
            continue
        candidates.append((stamp, entry.name, info.st_size))
    candidates.sort(reverse=True)
    return {
        "mode": "read_only",
        "keep": [name for _, name, _ in candidates[:keep]],
        "review_only": [name for _, name, _ in candidates[keep:]],
        "potential_reclaim_bytes": sum(size for _, _, size in candidates[keep:]),
        "ignored": sorted(ignored),
        "warning": "Names and metadata only; integrity, provenance and recovery points require operator verification. Never use this plan directly to delete files."
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", help="Dedicated scheduled snapshots only")
    parser.add_argument("--keep", type=int, default=14)
    args = parser.parse_args()
    print(json.dumps(plan(args.directory, args.keep), indent=2))
