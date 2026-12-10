# Unattended audit activation gates

Review only. The private pilot has completed an on-demand production audit. Do not enable unattended audits until the following gates pass and the operator explicitly approves activation.

## Stage and verify

- Pin the reviewed release, verify CI, preserve manual recovery snapshots and rehearse restoration separately.
- Verify SQLite JSON functions and scheduler retry boundaries on the actual host.
- Review effective systemd units, root-owned collector files, dedicated UID, resolver mounts, remaining /run visibility, socket permissions and resource limits.
- Confirm existing monitoring, API health, available memory and disk. Keep automatic deployment disabled.

## Controlled failure tests

Use an isolated disposable environment with the same reviewed firewall and service dependencies. Never mutate or flush the production monitoring firewall. Demonstrate startup rejection of mismatched policy and runtime detection of a policy mismatch. Verify watchdog failure stops the socket and active audit instances, prevents new connections, and requires reviewed recovery. Record actual detection latency; periodic verification is not instantaneous protection. Verify that a timer-triggered worker cannot bypass failed dependencies. Test malformed requests, unsafe DNS, redirects, oversized and slow responses, TLS failures, socket loss and approval revocation.

## Host activation

- Install reviewed candidate timer only after the above tests and backup gates pass. Verify units with systemd-analyze verify and inspect effective dependencies.
- With timer disabled, manually invoke the broker for an approved due target. Confirm successful or explicit unavailable outcome, correct account association, bounded runtime and no monitoring regression. A not-due target must not trigger collection; do not edit production timestamps to force eligibility.
- Review the 15-minute polling, seven-day success interval and 24-hour unavailable retry. One site per invocation. Confirm service failure reporting and operator response procedures.
- After explicit approval, enable and start the timer. Inspect actual next trigger and service results. Verify reboot persistence in an approved maintenance window and observe the first due scheduled audit. Do not claim unattended readiness before these checks pass.

## Stop and recover

Disable and stop the audit timer, stop the worker and socket, and verify all active audit instances are stopped. Preserve restrictive firewall rules and existing monitoring services. Inspect logs without exposing customer records or credentials. Do not automatically repair mismatched policy, delete audit history or restore over production data. Review root cause and obtain approval before restarting. Keep the customer history feature available if safe; disable it if necessary to contain an incident.

No production action is authorized by this document.
