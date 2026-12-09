# Private audit deployment gate

Do not enable automated audits yet. The existing HEAD checker and its firewall
must remain unchanged.

## Candidate architecture

- Trusted database broker selects one approved HTTPS URL per run.
- Broker communicates only over /run/siteguard-audit.sock.
- Separate root-owned audit code, dedicated unprivileged identity, no account
  database, credentials, home directory or writable code access.
- Dedicated verified egress policy: public IPv4 TCP 443 and explicitly approved
  DNS only; deny metadata, private networks, host addresses and local services.
- Socket permissions restricted to the trusted broker. No public HTTP route.
- Bound service lifetime, memory, concurrent connections and process count.
- No direct network fallback from the broker.

## Required before activation

1. Back up private accounts database using SQLite backup and test restoration.
2. Review firewall policy for the actual audit identity and host interfaces.
3. Stage the audit service without a timer. Verify restrictions independently.
4. Test malformed requests, oversized responses, redirects, private/mixed DNS,
   slow responses, TLS failures, socket loss and approval revocation.
5. Test only the explicitly approved SiteGuardHQ page first. Confirm the output
   contains indicators only and no raw HTML or arbitrary headers.
6. Confirm monitoring continues, account isolation holds and memory remains safe.
7. Review rollback and service shutdown. Enable scheduling only after approval.

The socket protocol does not independently verify account authorization; it
relies on the trusted broker and restricted socket access. No unit or firewall
configuration is installed by this change. The scheduler remains non-executable.
