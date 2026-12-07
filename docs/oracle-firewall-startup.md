# Firewall startup guard (staged, not live)

This phase adds a root-owned firewall startup helper and systemd dependency templates. The existing checker remains network-denied. Do not enable customer monitoring with these files alone.

## Review and install only after host staging

- Install the reviewed firewall_guard.py outside the ubuntu-owned checkout at /opt/siteguard-firewall/firewall_guard.py, owned by root, not writable by the application or checker. Use a root-owned /etc/siteguard-checker directory for the reviewed egress.nft and expected.json files.
- Generate the candidate using the actual checker UID, approved resolver, actual Oracle public IP and additional blocked networks. Review its syntax, semantics and host firewall interactions as described in oracle-egress.md.
- Establish expected.json independently from the reviewed policy using an isolated test environment with the matching nftables version, then compare it to the intended rules. Do not automatically trust or snapshot whatever happens to be loaded on the production host. The helper compares the complete ordered table structure, excluding handles, metadata and counter statistics. It does not independently prove the reference policy is safe.
- Validate the units with systemd-analyze verify on Oracle. Install the firewall service and dependency drop-ins only after review. The live-candidate files are templates, not active systemd drop-ins. They leave the network-denied checker profile intact.
- The firewall service checks whether its dedicated table exists, validates and installs the reviewed file if absent, and compares the result against expected.json. It refuses an existing mismatch and never flushes the ruleset. Failure must prevent the dependent socket and service instances from starting. It deliberately does not remove the table on stop.
- Verify service startup with missing reference files, an invalid policy and a changed loaded table, and verify that stopping the firewall service stops its dependent socket and active checker instances. Test with customer features disabled.

## Remaining safety boundary

Systemd dependency state is not kernel firewall state. A successful oneshot service does not continuously validate the nftables rules, and an external privileged firewall reload could remove or alter the table without stopping that service. This phase does not eliminate the check-to-use race or implement continuous runtime enforcement. Keep network-denied staging until a reviewed live profile provides independent containment and reliable firewall lifecycle control. Stop all checker workloads before any firewall changes. Validate persistence, reload and reboot behaviour on the actual host before activation.

The unit tests use mocked nft output. They do not validate nft syntax, real kernel enforcement, systemd dependency behaviour or the Oracle network. No configuration has been installed and no services have been enabled by this commit.
