"""Opt-in audit broker. Never performs direct website network requests."""
import os
from audit_scheduler import run_one
from isolated_audit import audit_via_socket

def main():
    for flag in ("SITEGUARD_AUDIT_WORKER", "SITEGUARD_PRIVATE_PILOT", "SITEGUARD_ISOLATED_AUDIT"):
        if os.getenv(flag) != "1":
            raise SystemExit("Audit worker disabled")
    run_one(os.environ["SITEGUARD_ACCOUNTS_DB"], audit_via_socket)

if __name__ == "__main__":
    main()
