# Cloud private pilot release readiness

Status: checklist only. No live server verification or deployment has been performed by this change.

## Before merge

- Verify CI on the complete release branch, review all changes against main, and obtain operator approval.
- Test sign-in, account isolation, approval revocation, site limits, reports and downloads in a disposable HTTPS environment.
- Keep public registration and billing disabled.

## Before deployment

- Record current deployed commit, service configuration and rollback procedure privately.
- Verify Oracle host disk, memory, firewall, HTTPS reverse proxy and localhost-only backend binding.
- Confirm secure session cookies, exact HTTPS origin, pilot flags, restricted worker network access and approved targets.
- Verify secrets and database permissions; never publish environment files or customer data.
- Make consistent SQLite backups using the SQLite backup API or a quiesced service. Include all required databases and private configuration. Store backups with restricted permissions and an independent recovery copy.
- Restore into an isolated directory, run integrity checks and verify application access with test accounts. Do not overwrite live databases for a restore drill.
- Confirm backup scheduling, retention, free disk capacity and failure notifications. Do not assume existing timers are enabled.

## Controlled release

- Obtain explicit deployment approval, use the reviewed commit and existing service procedure.
- Smoke-test health, sign-in, approved-site monitoring, report access and cross-account denial.
- Confirm monitoring and audit workers separately; leave disabled if isolation or capacity is unverified.
- Roll back on authentication, data integrity, monitoring or security regression. Preserve current data and assess schema compatibility before restoring any backup.

## Pilot gate

Invite only authorized test customers after all checks pass. Agree support and removal procedures. No payment collection, SLA or public launch until separately approved.
