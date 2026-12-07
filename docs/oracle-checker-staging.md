# Oracle checker staging — network denied

These files are templates for the existing Ubuntu Oracle instance. They are not installed by GitHub Actions or the pull deployer. Do not install or enable them remotely through application code.

## Before installation

Review the exact tested commit and the private pilot checklist. Record the existing deployed revision, service status, resource use and firewall configuration. Preserve the public monitor, Caddy and SSH. Keep customer API, UI, worker, registration and email flags off.

Create a dedicated non-login system user and group named siteguard-checker. It must have no sudo access or application group memberships. Prepare /opt/siteguard-checker as a root-owned, read-only-for-service directory. Copy only the reviewed isolated_checker.py, safe_transport.py, customer_sites.py, accounts.py and sessions.py modules from the pinned revision; these are the current standard-library import dependencies. Do not copy a database, .env file, SSH key, virtual environment or other repository contents. Check directory and file ownership and permissions. The checker must not run from the ubuntu-owned checkout.

## Stage the units

Review deploy/pilot/siteguard-checker.socket and siteguard-checker@.service against the installed systemd version. Validate using systemd-analyze verify after staging the files under /etc/systemd/system; inspect all warnings and errors before starting anything.

The socket is intended to be accessible only to root and the existing ubuntu broker identity. It activates one short-lived service per connection, with at most two concurrent connections. Its inherited stdin/stdout socket carries the bounded JSON protocol; stderr is separate. The service has a 96 MiB memory limit, CPU quota, eight-task limit, 12-second runtime limit, a read-only system filesystem, hidden home/data/runtime directories, no capabilities, a private network namespace and IPAddressDeny=any. These are provisional settings, not measured limits. Check whether the actual host enforces each control. The templates have not been tested on Oracle.

Start only the socket manually for a controlled test; do not enable it at boot or enable the broker. A malformed request and a valid example.com request must return a sanitized failure, never a successful public measurement in this network-denied stage. Verify the response is actually from the checker rather than a startup failure; review service logs and inspect systemd security and cgroup configuration. Verify the dedicated identity cannot read application data or SSH keys, write code, access other local sockets, or open network connections. Verify the socket rejects other unprivileged users. Stop the socket and any instantiated checker services after testing.

## Live egress is a separate step

Do not simply remove PrivateNetwork or IPAddressDeny. Before replacing the network-denied staging profile, implement and verify a dedicated network boundary that permits only the selected DNS resolver and authorised public IPv4 HTTP(S), with explicit denial of private, special-use, link-local, metadata, host-local and host-public destinations and IPv6. Account for Oracle's virtual networking and DNS configuration. Verify the restrictions using controlled tests, not production customer URLs. A separate reviewed live service configuration is required. No firewall rule is changed by these templates.

## Rollback

Stop the staged socket and all its active service instances. Remove only the staged unit files and dedicated staging code if required, then reload systemd. Confirm the public /health and /api/public/live endpoints and monitor timer are still working. Keep customer features disabled. Never delete the existing application or its databases as part of checker cleanup.
