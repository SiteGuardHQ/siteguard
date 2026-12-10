"""Trusted bootstrap for the isolated audit socket; install root-owned."""
import json
import sys
from pathlib import Path

ROOT = Path("/opt/siteguard-audit")
if Path(__file__).resolve() != ROOT / "entry.py":
    raise SystemExit("Audit bootstrap must be installed in trusted directory")
if not sys.flags.isolated:
    raise SystemExit("Isolated Python required")
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

from isolated_audit import MAX_REQUEST, handle_request

if __name__ == "__main__":
    result = handle_request(sys.stdin.buffer.readline(MAX_REQUEST + 1))
    print(json.dumps(result, separators=(",", ":")), flush=True)
