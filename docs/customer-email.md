# Customer email notifications (staged)

Email is disabled by default. The dashboard alert centre does not require an email provider. No SMTP service has been purchased or configured.

## Private pilot

- Confirm mailbox ownership and explicit opt-in outside the application. A trusted operator can then call set_verified_recipient in customer_email.py with the account ID and matching account email. Passing None withdraws consent. Do not expose this operator function to customers. Self-service email verification and preferences remain future work.
- The broker queues new incident transitions only when SITEGUARD_EMAIL_ENABLED=1 and the account has an opted-in address. It performs no SMTP I/O. A separate mail task sends at most five queued messages per invocation. The outbox caps records at 20 per account in a rolling 24-hour period and discards expired records. This cap assumes sites are not repeatedly deleted/recreated to remove queue records; review abuse controls before broader launch.
- Messages contain the hostname and event type, never full URLs, query strings, passwords or session tokens. No attachments, HTML or remote tracking.
- Claim records before sending to avoid automatic repeat attempts after an ambiguous provider response. A crash or network failure can lose a message. Provider acceptance is not proof of inbox delivery. Consent withdrawal and site deletion cancel queued messages, but cannot recall a message already claimed for sending.
- Keep the monitoring worker isolated from SMTP credentials. Supply SITEGUARD_SMTP_HOST, SITEGUARD_SMTP_FROM, SITEGUARD_SMTP_USERNAME and SITEGUARD_SMTP_PASSWORD only to a trusted separate mail service; do not commit secrets or paste them into chat. It uses implicit TLS with certificate validation on port 465.
- Configure the operator-approved mail provider, verified sender, applicable DNS records (SPF, DKIM, DMARC), provider quotas and a separate hard service timeout before enabling delivery. Verify outbound SMTP is permitted on the actual Oracle instance; do not assume that it is. If it is unavailable, design a provider-specific HTTPS adapter after review.
- Test consent, privacy, deliverability, expired queue items, failures and recovery with a single controlled mailbox. Keep the production email flag disabled until these checks pass. No mail is sent by unit tests.
- Before public launch, implement self-service verified email ownership, opt-out and account recovery, enforce a durable abuse quota independent of website deletion, and decide retention, monitoring and provider policy.

No customer or server activation is included in this change. Worker and database changes remain subject to manual deployment review.
