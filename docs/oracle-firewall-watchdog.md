# Runtime firewall watchdog (staged)

The watchdog periodically compares the installed dedicated nftables table to the independently reviewed expected.json reference using firewall_guard.py. It sends systemd readiness only after initial successful verification and sends a watchdog heartbeat only after a subsequent successful check. It exits on verification or communication failure; systemd also detects missing heartbeats. No automatic restart is configured.

## Installation and acceptance

Install the reviewed firewall_watchdog.py alongside firewall_guard.py in /opt/siteguard-firewall, root-owned and not writable by the application or checker. Review the runtime service and both live-candidate dependency drop-ins; they require the firewall service and runtime watchdog to be active before the socket and checker instances can start. Leave PrivateNetwork=yes and IPAddressDeny=any in the existing staging checker. Validate the units and actual host capabilities before staging.

The polling interval is two seconds plus verification time, with an eight-second systemd watchdog deadline after readiness. Slow checks can trigger conservative shutdowns. These are proposed settings, not measured guarantees.

With customer features disabled and the checker network denied, test:
- missing or mismatched reference and firewall table prevent readiness;
- stopping or killing the watchdog causes the socket and active checker instances to stop;
- controlled alteration or removal of only the dedicated staging table causes verification failure and dependent shutdown;
- a stalled verification stops heartbeats; check actual systemd failure and dependency behaviour;
- reboot, manual restart and existing public service remain healthy.

Do not alter other firewall rules during testing. Re-establish a reviewed policy and investigate failures before manually starting again. A new socket start can attempt to start dependencies again; no durable failure latch is implemented.

## Limits and final installation gate

Polling is not continuous enforcement: traffic could escape between a privileged rule change and detection. The guard does not check other tables, routing, UID changes, DNS setup or privileged interference. A live profile still needs independently enforced network containment and verified lifecycle control; do not remove the staging network deny settings based on watchdog tests alone.

The next practical step is a Terminal session on Oracle to inspect systemd, nftables, DNS, available resources and current service state, then install and test the network-denied checker according to oracle-checker-staging.md. Keep the public service unchanged and all customer features disabled. No live configuration or server changes are made here.
