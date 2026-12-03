"""Experimental scheduler. Run only in an isolated network environment."""
import logging
import os
import signal
import threading
from customer_worker import run_batch

def run_scheduler(path, stop, batch=run_batch, interval=60):
    if interval < 60:
        raise ValueError("Minimum scheduler interval is 60 seconds")
    while not stop.is_set():
        try:
            batch(path)
        except Exception:
            logging.error("Customer monitoring batch failed")
        if stop.wait(interval):
            break

def main():
    if os.getenv("SITEGUARD_CUSTOMER_WORKER") != "1":
        raise SystemExit("Experimental customer worker disabled")
    stop = threading.Event()
    def shutdown(signum, frame):
        stop.set()
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    run_scheduler(os.environ["SITEGUARD_ACCOUNTS_DB"], stop)

if __name__ == "__main__":
    main()
