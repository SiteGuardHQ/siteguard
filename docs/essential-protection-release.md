# Essential Protection private pilot release gates

This is a review checklist, not an executable deployment script or permission to deploy.

## Before activation
- Record exact production and candidate SHAs; require clean checkout, reviewed complete diff, passing CI and isolated full regression at candidate SHA. Review deployment allowlist; do not bypass it.
- Record backend, customer worker, backup and firewall/watchdog unit definitions and effective environment flags without exposing secrets. Confirm sufficient disk and memory.
- Take fresh consistent SQLite backups of customer and monitoring databases, verify integrity and rehearse restore separately. Preserve current code, unit files, drop-ins and credentials securely.
- Review candidate email service/timer and domain socket/template/worker/timer using systemd-analyze verify on target host before enabling. Confirm UID/GID, root-owned collector files, resolver mounts, firewall policy and watchdog dependencies. Keep timers stopped until approved.
- Obtain explicit operator approval for pinned release and each activation. Preserve private pilot and disabled public registration.

## Activation sequence
- Deploy reviewed code with email and domain worker flags off. Check health, authentication, approved website access and monitoring history.
- Install reviewed domain collector files and units; verify restrictive firewall and watchdog, socket ownership, bounded runtime and AF_UNIX broker. Test disposable approved target, then enable domain worker and hourly timer only after approval. Confirm actual scheduled execution.
- Install email credential via root-only file (directory 0700, file 0600), never in Git, shell history or logs. Verify recipient ownership and consent. Enable enqueue flag in relevant producer services and delivery flag in email service only after approval. Validate five-minute timer and controlled inbox delivery. SMTP acceptance is not proof of inbox delivery.
- Confirm no unexpected queued notifications, resource pressure or customer data exposure. Review dashboard in authenticated browser. Keep pilot limited to three customers and five approved websites total.

## Rollback
- Stop new email/domain timers and workers first; stop domain socket and active collector instances. Disable producer flags and restore prior effective service configuration. Preserve restrictive firewall rules and existing checker/watchdog services.
- Restore prior reviewed code SHA and restart only affected backend/worker services after compatibility review. Verify health and existing customer monitoring.
- Preserve post-release customer data; do not blindly overwrite live databases. If schema/data recovery is required, stop writers, take a fresh snapshot, review migration compatibility and reconcile post-backup changes before explicitly approved restore.
- Check pending notifications before reactivation; attempted messages cannot be recalled. Document failure and retain evidence without secrets.
- Do not claim release readiness until actual target-host verification and operator sign-off are complete.
