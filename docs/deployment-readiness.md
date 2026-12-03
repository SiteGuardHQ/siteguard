# Deployment readiness

SiteGuard is experimental. The owner-only edition is the first intended deployment target. Do not advertise a production SaaS yet.

## Owner-only pilot gates
- Verify current CI, then run Docker Compose and browser smoke tests.
- Keep API and dashboard bound to loopback behind a TLS reverse proxy; verify authentication and avoid exposing the raw API.
- Set independent random secrets, protect environment files and configure backups with a tested restore.
- Use only operator-approved URLs. Do not put private URLs or secrets in public CI artifacts.
- Verify restart persistence, alerts, logs and recovery.
- Keep SITEGUARD_CUSTOMER_API, SITEGUARD_REGISTRATION and SITEGUARD_CUSTOMER_WORKER set to 0.

## Customer SaaS gates (not completed)
- Isolate the monitoring worker from account secrets and internal services; design a restricted job/result interface.
- Enforce outbound firewall policy blocking private, link-local, metadata, internal and other prohibited destinations, including IPv6. Permit only approved DNS and public HTTP(S); verify against the actual hosting network.
- Keep the current network_mode: none worker staging configuration until this is tested. Do not enable it as a live worker.
- Verify DNS pinning, timeout, redirect handling and TLS in integration tests.
- Add email verification, password recovery, abuse controls, session lifecycle and cross-account browser tests.
- Test data retention, backups, restore, deletion and privacy controls.
- Establish capacity limits, monitoring and incident response; review dependencies and security before accepting payments.

No cloud provider or paid service has been selected. CI success alone does not establish production readiness.
