# Scheduled backup activation checklist

Review only. Do not enable the timer from GitHub. Obtain operator approval on the host.

1. Verify the pinned release and successful CI. Record current service configuration, installed utility version and timer state. Preserve existing manual snapshots.
2. Provision /home/ubuntu/siteguard-private/scheduled-backups owned by ubuntu:ubuntu with mode 0700. Verify it is a real directory, not a symlink. Keep manual backups in the existing backups directory.
3. Install the reviewed backup utility and retention planner as root-owned files under /opt/siteguard-backup. Install the reviewed service and timer. Run systemd-analyze verify and daemon-reload. Keep the timer disabled.
4. Run the service manually. Require successful exit, private snapshot permissions, sufficient disk headroom and SQLite integrity and foreign-key checks. Restore a copy in a separate private temporary directory and verify it without modifying production.
5. Run the read-only retention planner against scheduled-backups as ubuntu. Review output; never pipe it into a deletion command. Confirm monitoring and customer dashboard remain healthy.
6. Before activation, review storage growth, operational alerts for failed jobs, reboot behavior and an operator-owned retention review process. Automatic pruning is not implemented. The 14-snapshot target is advisory, not an enforced cap.
7. Only after approval, enable and start the daily timer. Persistent=true can trigger a missed run immediately. Inspect the next trigger and service result; verify after reboot and after the first scheduled run.

## Rollback

Disable and stop the timer, check for an active backup service and allow it to finish safely where possible. Restore the previously reviewed service and utility if necessary, reload systemd, and verify monitoring. Preserve all snapshots and never restore over the live database automatically.

Local backups do not protect against complete VM or disk loss. Separate protected recovery copies remain a commercial launch gate.
