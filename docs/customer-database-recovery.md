# Private customer database recovery

Review-only operator procedure. Do not enable scheduling or restore production until rehearsed.

## Backup
Use the trusted backup_accounts.py utility as the database owner with the configured accounts database and a dedicated owner-only 0700 backup directory outside the repository. Run with a bounded execution timeout. Check exit status, available disk space and resulting 0600 file. The helper rejects snapshots without the customer accounts table and its required columns, including owner monitoring-only databases. Never upload customer databases to GitHub or public artifacts. Keep an independently encrypted off-host copy before relying on this for disaster recovery.

## Rehearsal
Use an isolated private directory and copy a verified backup there. Open the copy with SQLite and check PRAGMA integrity_check (exactly ok), PRAGMA foreign_key_check (no rows), expected schema and record counts. Use a compatible application version with all network workers, timers, email and public endpoints disabled. Test access isolation using synthetic accounts separately. Do not print personal records or credentials.

## Production recovery gate
Require explicit operator approval and a maintenance window. Inventory every process and timer accessing the accounts database, including API, customer worker, audit worker and any email or recovery jobs. Stop timers and writers and confirm no open database handles. Keep ingress unavailable during recovery.

Preserve the current database and any WAL/SHM sidecars together in a private quarantine directory after all writers stop. Create a separate verified recovery copy on the same filesystem, with correct ownership and mode 0600. Do not attach stale sidecars to the restored database. Replace only after verifying integrity, schema compatibility and a rollback plan. Never overwrite the only backup.

Historical snapshots can resurrect revoked approvals, deleted accounts, old passwords or sessions. Reconcile current revocations and deletions from independent trusted records, invalidate restored sessions and recovery tokens using reviewed application-compatible procedures, and keep all workers disabled until authorization is confirmed. If reconciliation is impossible, do not reopen customer access.

Verify health, account isolation, approval state, history and worker configuration before selectively restarting services. On failure stop all writers again and restore the quarantined original database and its matching sidecars. Record the outcome without customer secrets.

## Outstanding
Host-specific commands, retention, encrypted off-host storage, execution limits and a successful isolated restore rehearsal are required before unattended backups or production recovery. Local snapshots do not protect against total server loss.
