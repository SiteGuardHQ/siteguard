"""Append monitoring snapshots to a local JSON Lines file."""
import json
from pathlib import Path

def append_history(path, report):
    with Path(path).open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(report, separators=(",", ":")) + "\n")
