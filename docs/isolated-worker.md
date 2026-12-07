# Isolated customer monitoring (staged, not enabled)

The existing Oracle public pilot is unaffected. Do not expose customer registration or run the customer worker against untrusted URLs yet.

## Process boundary

The trusted broker (customer_worker.py) reads due sites from the account database and writes account-scoped results. It sends only a normalized URL over a local Unix stream socket (/run/siteguard-checker.sock). The checker (isolated_checker.py) handles one newline-delimited JSON request and returns a bounded, sanitized status/duration result. No account identifiers, passwords, session tokens, database handles or internal exception messages cross the socket. The broker does not fall back to direct network access.

This protocol is not an operating-system sandbox. A separate deployment step must enforce the following.

## Oracle installation design

- Create a dedicated unprivileged checker identity without interactive login, sudo or membership in the application account's groups.
- Install a reviewed root-owned code copy in a dedicated read-only directory outside /home/ubuntu/siteguard. Include only the checker and its required modules; never copy databases, credentials, private keys or environment files.
- Use systemd socket activation with Accept=yes, a socket accessible only to the trusted broker, and one bounded checker service per accepted connection. Use standard input/output for the request and response; keep diagnostics off the protocol stream.
- Sandbox the checker with ProtectHome=yes, ProtectSystem=strict, PrivateTmp=yes, PrivateDevices=yes, NoNewPrivileges=yes, a cleared capability bounding set, and restrictions on address families. Deny access to application data, cloud-agent sockets and other local IPC endpoints. Enforce a hard service lifetime, memory/process limits and bounded concurrent connections. Validate the actual systemd configuration on the host before activation.
- Start staging with network access denied. Independently enforce egress rules for the checker identity or dedicated namespace: deny local/private/link-local/special-use destinations, cloud metadata, the instance's own public IP and internal or operator-controlled endpoints; disable IPv6 outbound connections for this pilot. Allow only the chosen DNS resolver on its required ports and public IPv4 TCP 80/443 after the deny rules. Preserve existing Oracle firewall and SSH access. Application-level DNS checks are additional defense, not a replacement for these rules.
- Do not expose the Unix socket through Caddy or the public API. The broker remains disabled until the network policy and socket permissions are verified.
- Start with a single invited test account and explicitly authorised targets. A separate ownership/authorization and abuse-control review is required before opening signups.

## Acceptance tests before live use

1. Checker identity cannot read the account database, SSH keys or application environment, cannot write code, and cannot connect to local application/administrative sockets.
2. Cloud metadata, local and private destinations, the host public IP, IPv6, and disallowed ports are blocked by the actual network policy. Test DNS exception and public HTTP(S) access separately using controlled targets.
3. Verify TLS hostname validation, DNS pinning, no redirect following, timeout and concurrent connection limits. Test malformed and oversized protocol messages.
4. Verify the broker fails closed when the socket is missing or checker fails; no direct HTTP fallback and no raw internal errors in history.
5. Check account isolation, scheduling, memory use and persistence under a small controlled workload. Confirm the public example.com pilot remains healthy.
6. Keep registration disabled; verify backups, deletion, rate limits, email/account recovery and privacy requirements before a wider release.

## Deployment boundary

The installed Oracle pull deployer intentionally refuses changes to customer_worker.py and other sensitive storage modules. This phase requires manual review and a later Terminal session to install the isolated OS service and egress policy; do not bypass that gate or automatically enable customer access. No new paid resources are proposed. Unit tests exercise the protocol, not the live Oracle sandbox.

## Initial broker workload limits

The broker processes at most five due websites sequentially per batch, with one check per site due no sooner than 900 seconds after the last recorded result. It gives each due account one turn before processing additional due sites for that account, ordered by oldest last check within each turn. A nonblocking filesystem lock in the trusted database directory prevents overlapping broker runs using the same resolved database path. Keep the lock file in place and use a local filesystem.

The 40-second batch budget is soft: no further check starts after it expires, but an in-progress socket request and SQLite work can take additional time. The isolated checker has its own deadline. Configure a separate broker service timeout and verify shutdown behavior before enabling a timer. History is capped at 500 snapshots per account; this is not a guaranteed number of days of retention.

For the first invited pilot, propose a one-minute broker timer, at most five saved websites per account, and no more than five accounts (25 targets) provisioned manually. These are trial limits, not a measured capacity claim or an enforced global account cap. Measure actual batch durations, CPU, available memory, database growth, backlog and missed checks before increasing limits. A saturated worker may check less often than the 15-minute target. Keep all live customer flags disabled until the isolation and load tests pass.
