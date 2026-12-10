# Private audit deployment gate

Do not enable automated audits yet. Keep the existing HEAD checker and firewall unchanged.

## Architecture

- Trusted database broker selects one approved HTTPS URL per run.
- Broker communicates only over /run/siteguard-audit.sock; no network fallback.
- Root-owned audit code, dedicated unprivileged identity, no account database access.
- Dedicated egress policy: public IPv4 TCP 443 and approved DNS only.
- Restricted socket permissions, bounded runtime, memory and concurrency.
- Socket authorization relies on the trusted broker, not independent account verification.

## Pilot deployment evidence: 2026-12-09

Operator terminal and dashboard screenshots confirmed production commit 9045cb3, 105 passing staging tests, SQLite backup recovery rehearsal, audit firewall verification, restricted network connection tests, malformed request rejection, socket shutdown when the watchdog stops, successful approved HTTPS collection, test database storage, production audit storage and authenticated dashboard display. First production report showed 5 of 7 indicators present (71/100). Production health recovered after planned restarts. These are point-in-time observations, not a security certification.

The Ubuntu host required the dns-isolation.conf drop-in to avoid 226/NAMESPACE. The drop-in masks /var, /home, /root and /tmp rather than all of /run, and binds the dedicated resolver to the actual resolver symlink target. Verify effective mounts on each host. Remaining /run visibility and shared broker identity require review.

## Remaining gates before unattended activation

1. Verify actual firewall tampering detection and fail-closed recovery in a controlled test; watchdog stop dependency alone is insufficient.
2. Review effective sandbox, runtime directory visibility, DNS isolation and broker socket permissions.
3. Complete negative tests for oversized responses, redirects, mixed/private DNS, slow responses, TLS failure, socket loss and approval revocation.
4. Verify backup retention, disk limits and recovery procedures before enabling daily backups.
5. Review audit timer ordering, resource budgets, reboot behavior, monitoring continuity and rollback before explicit operator approval.

Customer audit history is enabled in the private pilot. The audit worker has run successfully on demand. Automatic audit scheduling, automatic deployment and daily backup scheduling remain intentionally disabled as of the deployment session. Public registration remains disabled. Recheck actual host state before any activation.
