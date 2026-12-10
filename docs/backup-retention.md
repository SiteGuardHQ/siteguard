# Private pilot backup retention proposal

Daily scheduling remains disabled until implementation, tests and operator approval.

## Proposed defaults (not active)

- One verified SQLite snapshot per day; serialize scheduled and manual jobs.
- Retain the newest 14 scheduled snapshots; preserve separately designated recovery points.
- Require at least 1 GiB free space and sufficient space for the new snapshot plus temporary overhead before writing. Stop and report insufficient capacity; never delete backups to make a failed backup succeed.
- Prune only after a new snapshot passes integrity and foreign-key checks and is durably published. Preserve at least two independently verified recovery points.
- Manage only explicitly identified scheduled snapshots in a private dedicated directory; never follow symlinks or delete manual backups, unknown files or the source database.
- Provide a dry-run deletion plan and require operator review before enabling pruning.

## Activation tests

Test concurrency, low disk space, corrupt database, interrupted backup, failed verification, unexpected files, retention boundaries, permissions and isolated restoration. Confirm timer ordering and reboot behavior. Inspect logs and verify monitoring remains healthy.

Local snapshots protect against some application failures, not loss of the Oracle VM or its disk. A separate protected recovery copy and a tested restore procedure are required before commercial launch. No paid storage is authorized by this proposal.
