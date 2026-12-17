# Review-only email candidate

Do not install or enable without explicit approval. No secrets belong in Git.
The service defaults to disabled. Store the Gmail app password on the server
in /etc/siteguard-email/smtp-password, root-owned mode 0600, parent mode 0700.
Use an interactive secret prompt, not a shell argument or command history.
systemd loads it into a service credential file. Never print the credential.

First use a disposable accounts database, verified support mailbox and an
explicit temporary service override enabling email and pointing to that database.
Enqueue one approved alert, start the service, inspect outbox state and confirm
receipt manually (including spam). Run again and verify no second send.
Revoke a target with pending mail and reapprove; old mail must stay cancelled.
Validate timer in isolation before installing production units. The backend
and monitoring workers also require explicit email enablement to enqueue.
SMTP accepted is not inbox delivery. In-flight messages cannot be recalled.
Stop timer and service and disable enqueueing to roll back. Revoke app password
if exposed. No production installation is authorised by this document.
