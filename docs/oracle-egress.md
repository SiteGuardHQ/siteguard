# Oracle checker egress — review-only candidate

Do not activate customer monitoring yet. The existing network-denied staging unit remains unchanged. This candidate is for the dedicated siteguard-checker OS identity only; it is not a replacement for the host firewall or an OCI security list.

## Prepare and review

- Confirm the checker identity has a stable, exclusively assigned numeric UID, no privileged groups, no capabilities, and no other workloads using that UID. Record the existing nftables and iptables rules and backend, including rules installed by Oracle. Do not flush or replace them.
- Confirm the host's current public IPv4 address from the OCI console, its local addresses and routes, and any additional internal or operator-controlled networks reachable through publicly numbered addresses. Include all of these relevant nonlocal ranges in the deny arguments.
- Choose an operator-approved public IPv4 recursive DNS resolver reachable from the server on UDP and TCP port 53. No resolver is selected by this repository. Do not use the metadata address, a loopback stub, or the OCI link-local resolver as a broad exception. If public DNS is unavailable, stop and redesign the DNS boundary.
- The generator deploy/pilot/render_egress.py prints a standalone nftables candidate using the dedicated UID, approved resolver and actual host public IP. It does not run nft or alter the host. Generate using the reviewed source and real host values, then review the resulting policy and store the approved copy under root ownership. A local root-owned resolver configuration and suitable NSS configuration are needed so the checker actually uses that resolver rather than a local DNS proxy or Unix socket.
- Validate the candidate with nft --check --file against the installed kernel and ruleset. Inspect interactions with the existing output hooks, NAT, routing, socket ownership and Oracle networking. The generated table uses a separate output hook with default accept for other identities, and a final drop for the checker. It neither grants connectivity through other firewall chains nor guarantees isolation from rules not yet reviewed.

## Staged installation and acceptance

Stop the checker socket and all checker instances before any firewall or unit change. Keep the broker and customer API/UI disabled. Install only the reviewed dedicated table atomically, after confirming its name is unused. Never flush the ruleset. Verify the loaded policy matches the reviewed file and test persistence and boot ordering before any live service is enabled.

A separate live checker service configuration must require successful policy installation before accepting work; do not simply remove PrivateNetwork=yes or IPAddressDeny=any from the staging template. Do not rely on a one-time successful firewall command. Ensure the live checker cannot run without the policy present, including after reboot or firewall reload; stop checker workloads before changing/removing it. Keep the filesystem and privilege restrictions from staging. If enforcement or reliable lifecycle coupling cannot be demonstrated, retain the network-denied staging profile.

Verify, under the actual checker identity and intended service confinement:
- Only the selected resolver's TCP/UDP DNS port works; its other ports do not.
- Controlled authorized public IPv4 HTTP(S) targets work; TLS verification and the bounded check timeout still apply.
- Private, link-local, metadata, special-use, local, host-public, IPv6 and other disallowed destinations and ports are blocked. Review firewall counters as evidence; a failed application request alone does not prove firewall enforcement.
- The checker cannot reach internal services through local IPC, inherited credentials or other processes.
- Public monitoring, Caddy, SSH and the existing monitor timer remain unaffected.

The renderer unit tests validate text generation and input constraints, not kernel enforcement. The candidate has not been syntax-checked or applied on Oracle. No live service or persistence unit is supplied here.

## Rollback

Stop the checker socket, all instances and broker before removing the dedicated policy. Remove only its own reviewed nftables table; preserve all pre-existing rules. Restore the network-denied staging profile. Verify the public monitoring endpoints and SSH access. Keep customer flags off until the full acceptance checklist passes.
