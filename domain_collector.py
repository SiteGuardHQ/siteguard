"""Socket-activated entry point; requires reviewed OS sandbox and hard timeout."""
import json
import sys
from domain_rdap import lookup

def main():
    result = None
    try:
        raw = sys.stdin.buffer.read(1025)
        if len(raw)<=1024 and raw.endswith(b"\n"):
            request = json.loads(raw)
            if isinstance(request,dict) and set(request)=={"domain"}:
                result = lookup(request["domain"])
        encoded = json.dumps(result,ensure_ascii=True).encode()
        if len(encoded)>8192:
            encoded = b"null"
    except (ValueError,OSError,RecursionError):
        encoded = b"null"
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()

if __name__ == "__main__":
    main()
