"""Root-owned pilot firewall startup helper; never flushes or removes rules."""
import argparse
import json
import subprocess
from pathlib import Path

NFT = "/usr/sbin/nft"
TABLE = "siteguard_checker"
POLICY = Path("/etc/siteguard-checker/egress.nft")
EXPECTED = Path("/etc/siteguard-checker/expected.json")

def canonical(document):
    """Ignore nft metadata, object handles and counter statistics only."""
    if not isinstance(document, dict) or set(document) != {"nftables"} or not isinstance(document["nftables"], list):
        raise ValueError("Invalid nft document")
    result = []
    for entry in document["nftables"]:
        if not isinstance(entry, dict) or len(entry) != 1:
            raise ValueError("Invalid nft entry")
        kind, body = next(iter(entry.items()))
        if kind == "metainfo":
            continue
        if kind not in ("table", "chain", "rule") or not isinstance(body, dict):
            raise ValueError("Unexpected firewall object")
        body = dict(body)
        body.pop("handle", None)
        if kind == "rule":
            expressions = body.get("expr")
            if not isinstance(expressions, list):
                raise ValueError("Missing rule expressions")
            body["expr"] = [
                {"counter": None} if isinstance(expr, dict) and set(expr) == {"counter"}
                and (expr["counter"] is None or isinstance(expr["counter"], dict) and set(expr["counter"]) <= {"packets", "bytes"})
                else expr for expr in expressions
            ]
        result.append({kind: body})
    tables = [entry["table"] for entry in result if "table" in entry]
    if len(tables) != 1 or tables[0].get("family") != "inet" or tables[0].get("name") != TABLE:
        raise ValueError("Unexpected firewall table")
    return result

def run_nft(*args):
    return subprocess.run([NFT, *args], check=True, capture_output=True, text=True, timeout=10).stdout

def verify(expected, execute=run_nft):
    live = json.loads(execute("-j", "-s", "list", "table", "inet", TABLE))
    if canonical(live) != canonical(expected):
        raise RuntimeError("Checker firewall differs from reviewed policy")

def prepare(expected, policy=POLICY, execute=run_nft):
    # Validate the reviewed reference before touching the kernel.
    canonical(expected)
    listed = json.loads(execute("-j", "list", "tables"))["nftables"]
    if not isinstance(listed, list):
        raise ValueError("Invalid table listing")
    present = any(isinstance(entry, dict) and isinstance(entry.get("table"), dict)
                  and entry["table"].get("family") == "inet"
                  and entry["table"].get("name") == TABLE for entry in listed)
    if not present:
        execute("--check", "--file", str(policy))
        execute("--file", str(policy))
    # An existing mismatch is not repaired automatically.
    verify(expected, execute)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify"))
    args = parser.parse_args()
    try:
        expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
        if args.action == "prepare":
            prepare(expected)
        else:
            verify(expected)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError):
        raise SystemExit("Checker firewall startup verification failed; keep checker disabled")

if __name__ == "__main__":
    main()
