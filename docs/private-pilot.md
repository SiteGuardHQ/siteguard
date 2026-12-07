# SiteGuard private customer pilot — deployment checklist

Status: staged in GitHub; customer access and customer monitoring remain disabled on Oracle. This is not a public or paid launch.

## 1. Review and preserve the current service

- Confirm CI and build verification on the intended commit. Review database and worker changes manually; the installed pull deployer deliberately rejects them.
- Record the current deployed commit, systemd configuration, Caddy configuration, available memory and disk, and public /health and /api/public/live responses.
- Back up persistent databases and reports using a consistent SQLite backup where applicable, restrict backup permissions, and verify restore to a separate location.
- Do not change SSH access, existing cloud firewall rules or public monitoring while staging the isolated checker.

## 2. Stage isolated checker

- Follow docs/isolated-worker.md. Install a reviewed root-owned checker code copy outside the application home, under a separate unprivileged identity.
- Configure the private Unix socket and bounded systemd checker services. Verify filesystem permissions, service lifetime, memory and process limits, and outbound restrictions on the actual host. Start network-denied and do not enable network access until the policy is reviewed.
- Test that metadata, private/local addresses, the host's own public address, disallowed ports and IPv6 destinations cannot be reached, and that the checker cannot read accounts or SSH credentials. Test authorised public targets, TLS verification and timeouts.
- Keep the broker timer off until these checks pass. Do not add public API routes for the checker or bypass the deployment gate.

## 3. Stage the customer application

- Manually review and deploy a tested commit with the customer flags still disabled.
- Use an absolute database path in a private, backed-up application data directory, separate from the public repository and demo results.
- With the customer routes still inaccessible from the public internet, prepare matching API and broker settings: SITEGUARD_PRIVATE_PILOT=1; SITEGUARD_REGISTRATION=0; SITEGUARD_EMAIL_ENABLED=0. The customer origin must be exactly https://siteguardhq.duckdns.org.
- Provision a single invited account using trusted local account tooling. Obtain explicit consent and evidence of authorisation for each exact target URL. Do not use real credentials in commands, GitHub, chat or screenshots. Use a secure password prompt.
- Use pilot_policy.approve_target only after authorisation is confirmed. Maximum five accounts with approvals, five exact URLs per account, 25 approvals total. Query strings are prohibited. These caps are not measured server capacity. Never treat manual approval as a substitute for network isolation.
- Review reverse proxy routing: customer page and script, required customer API paths and methods only, with request size limits. Keep owner endpoints, docs, raw API and internal sockets inaccessible. Verify flags and route restrictions before exposure.

## 4. Controlled pilot acceptance

- Only after the isolation gates pass, enable the isolated checker, broker and customer UI/API for the invited test account. Keep registration and email delivery off. Begin with explicitly authorised test URLs and a single customer.
- Verify login, logout, cookie properties, cross-account isolation, origin checks, exact target approval, revocation, history, TLS status and alerts. Revocation prevents later checks, but cannot cancel a check already in flight; discard results if approval has since been revoked.
- Verify the same-origin dashboard in Safari, including refresh, stale results and sign-out. Verify the public monitoring page is unaffected.
- Observe resource use and scheduling delays before increasing the pilot size. Exercise recovery and rollback. If isolation, authentication, resource limits or public pilot checks fail, disable the customer API/UI and broker/checker, remove customer proxy routes and restore reviewed code/configuration. Preserve customer data securely; do not roll back a database by blindly checking out code.
- Document how invited users can request data deletion, stop monitoring, report incidents and recover access through the trusted operator. Keep self-service recovery and email delivery disabled until their separate gates pass.

## 5. Not yet ready for public launch

Self-service ownership verification, email verification/recovery, durable abuse quotas, privacy and service terms, retention and deletion, backups and restore, capacity evidence, real email delivery and subscription billing require further review. Do not accept payments or advertise an SLA for this pilot.

A later Terminal session is required for the host-side steps. Nothing in this checklist changes Oracle automatically.
