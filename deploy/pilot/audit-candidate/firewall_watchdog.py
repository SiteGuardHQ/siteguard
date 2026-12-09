"""Runtime policy verification watchdog. Does not modify firewall rules."""
import os
import socket
import subprocess
import sys
import time

INTERVAL = 2
GUARD = "/opt/siteguard-audit-firewall/firewall_guard.py"

def verify_policy():
    subprocess.run([sys.executable, "-I", "-B", GUARD, "verify"],
                   check=True, capture_output=True, timeout=12)

def notify(message):
    address = os.environ.get("NOTIFY_SOCKET", "")
    if address.startswith("@"):
        address = "\0" + address[1:]
    elif not address.startswith("/"):
        raise RuntimeError("Systemd notification socket required")
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as conn:
        conn.settimeout(1)
        conn.connect(address)
        conn.sendall(message.encode("ascii"))

def monitor(check=verify_policy, report=notify, sleep=time.sleep):
    check()
    report("READY=1\nWATCHDOG=1\nSTATUS=Audit firewall verified")
    while True:
        sleep(INTERVAL)
        check()
        report("WATCHDOG=1")

def main():
    try:
        monitor()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        raise SystemExit("Audit firewall verification failed; manual review required")

if __name__ == "__main__":
    main()
