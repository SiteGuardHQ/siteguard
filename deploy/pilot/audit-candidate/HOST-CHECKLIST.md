# Oracle pilot deployment gates

Review only. No automatic installation or activation.

## 1. Read-only inventory
Confirm current application commit, clean checkout, deployment timer inactive, available memory and disk, existing checker firewall and watchdog health, customer worker timer, API and Caddy health. Inspect actual unit definitions, database owner/mode, resolver symlink, NSS hosts configuration, host addresses and routes. Do not print credentials, environment secrets or customer records.

## 2. Backup first
Install reviewed backup utility root-owned. Create private backup directory as database owner. Verify manual backup, integrity and foreign keys on a separate recovery copy. Rehearse recovery without production writes. Check WAL access under proposed service sandbox; do not enable timer if backup fails. Establish retention and disk monitoring before unattended operation.

## 3. Stage audit code
Use a pinned reviewed commit and separate staging directory. Run automated tests in a separate environment. Follow INSTALL.md for trusted module manifest and dedicated UID. Verify root ownership, no writable code paths and isolated Python imports. Provision resolver files matching reviewed egress policy; verify namespace mounts and NSS behavior. Independently validate expected nft JSON in an isolated test environment. Never flush host firewall.

## 4. Validate before activation
Use systemd-analyze verify on candidate units and drop-ins. Review effective configuration, ordering and resource limits. Keep audit UI flag and all audit timers disabled. Test firewall startup mismatch rejection and watchdog shutdown in a controlled environment before using production. Verify socket permissions, no database access from collector, no Internet sockets from broker, and blocked local/private/metadata/IPv6 destinations. Use controlled fixtures for redirect, unsafe DNS, oversized and slow response tests. Confirm no interference with existing checker rules.

## 5. First approved audit
Only after operator approval, start the verified firewall and watchdog, then socket. Run one manual broker invocation for the approved pilot target. Confirm fixed-schema stored result or explicit unavailable state, no raw HTML, correct account association and resource use. Verify existing monitoring and public health again. Enable audit history UI only after review; no timer yet.

## 6. Stop and rollback
On failure stop audit worker, socket and active audit instances, then watchdog and audit firewall unit. Leave restrictive firewall rules in place. Never flush rules or stop existing checker services. Keep audit UI disabled. Restore application version only using reviewed coordinated rollback and database compatibility checks. Record outcomes and require explicit approval before retry.

Host-specific commands depend on inventory results. No production recovery, firewall mutation or activation is authorized by this document.
