# Review-only audit installation manifest

Do not activate until backup and restore rehearsal succeeds. Use a reviewed pinned commit, not an unreviewed moving branch.

## Trusted files
Install entry.py from this directory and the following repository-root modules into /opt/siteguard-audit: isolated_audit.py, audit_transport.py, safe_transport.py, website_audit.py, customer_audits.py, customer_sites.py, pilot_policy.py, accounts.py, sessions.py. Review transitive imports and smoke-test using isolated system Python. Install only code, never databases, secrets or environment files. All directories and code must be root-owned and not writable by the audit identity or ubuntu.

Install firewall_guard.py and firewall_watchdog.py into /opt/siteguard-audit-firewall with the same ownership. Provision a dedicated non-login audit UID. Render and independently review the firewall policy for the actual UID, server public addresses, private networks and approved resolver. Store policy and independently verified expected JSON under /etc/siteguard-audit, root-owned. Never derive the expected reference from an unreviewed live policy.

## DNS isolation
Prepare dedicated root-owned resolv.conf with only the approved public IPv4 resolver matching the firewall policy, options timeout:2 attempts:1. Prepare a reviewed copy of host nsswitch.conf with hosts: files dns and no resolve, mdns or other host lookup modules. Review hosts file for internal aliases. Bind these configuration files read-only over /etc/resolv.conf and /etc/nsswitch.conf in the audit service mount namespace. Verify actual mount targets on Ubuntu (including resolver symlinks). Confirm DNS does not use a local resolver or Unix socket and all non-approved egress fails. Do not change the host-wide resolver. Verify CA certificates remain readable.

## Activation gates
Validate all systemd units on the actual host. Keep the worker manual, no timer. Socket owner ubuntu is a shared trusted identity, not independent account authorization; review this boundary before expanding beyond private pilot. Verify the broker cannot open Internet sockets, audit identity cannot read customer data, firewall startup rejects mismatch, and watchdog failure stops socket and active instances. Test malformed requests, unsafe DNS, redirects, oversized responses and deadlines using controlled targets. Do not weaken isolation to fix failed tests.

First run only against the explicitly approved pilot website. Confirm stored report, customer authorization, resource use and existing monitoring health. Keep customer audit UI flag off until successful review. Stop audit worker, socket and active instances on failure; preserve firewall rules and existing monitoring. Do not flush nftables. Document host-specific rollback and test results before scheduling.
