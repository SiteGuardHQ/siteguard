"""Explicitly enabled broker entry point; no direct network transport."""
import os
from domain_scheduler import run_batch
from domain_socket import collect

def main():
    if os.getenv("SITEGUARD_DOMAIN_WORKER") != "1" or os.getenv("SITEGUARD_PRIVATE_PILOT") != "1":
        return 0
    return run_batch(os.environ["SITEGUARD_ACCOUNTS_DB"],collect)

if __name__ == "__main__":
    main()
