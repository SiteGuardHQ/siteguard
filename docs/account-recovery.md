# Account recovery (staged, internal only)

The recovery module implements hashed, purpose-specific, single-use tokens. Email verification expires after 24 hours; password reset expires after 30 minutes. Issuing a replacement invalidates the previous token for that purpose. Tokens bind to the account's current email address. Password reset requires a verified address, atomically changes the password and deletes existing sessions and recovery tokens.

No public route, email message or customer dashboard control invokes these functions yet. Public registration stays disabled. Verification and alert-email opt-in are separate: mailbox verification does not grant permission to send monitoring alerts.

## Before exposing recovery

- Use the trusted configured HTTPS customer origin for recovery links. Never use a request Host header to construct links. Avoid tokens in query strings, access logs, analytics, referrers or browser storage; prefer fragment-to-POST redemption with a no-store page and explicit user confirmation.
- Provide uniform responses for existing and unknown accounts, bounded per-recipient and global issuance limits, and redemption rate limits. Do not return raw tokens in an API response. Deliver verification and reset messages only to the bound mailbox through the configured trusted provider.
- Design safe delivery and resend behavior; the alert outbox is not suitable for storing raw recovery tokens. Keep tokens out of logs and persistent plaintext storage.
- Revoke sessions on password reset; review the login/reset concurrency race so an in-flight login using an old password cannot create a surviving session. Review email changes and session revocation across concurrent requests before public activation.
- Test the full flow with an actual controlled mailbox, including expired links, replay, concurrent redemption, abuse limits, and cross-account isolation.
- Require verified email before any future public signup can submit monitored websites. Keep verification separate from notification preferences.

These are internal primitives, not a completed self-service feature. The current Oracle deployment and public demo are unchanged.
