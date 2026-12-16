# Domain protection candidate

Disabled by default. The offline parser is not a live monitoring service.

## Required integration
- Operator confirms the exact registrable domain associated with an approved customer site; never infer it by taking the last two labels.
- Use reviewed registry RDAP endpoints from the IANA DNS bootstrap registry. No arbitrary customer endpoints or automatic redirects.
- Run retrieval in a separate restricted network collector without account database access. Validate public destination addresses and pin connections with TLS hostname verification.
- Bound response size, request duration, concurrency and lookup frequency. Treat unsupported registries, rate limits, malformed responses and missing dates as unavailable.
- Broker rechecks account, site, domain mapping and approval before persisting results. Deduplicate warnings per expiry date. Unknown results must not clear previous warnings.
- Never retain raw registration responses or contact information.
- Test revoked approvals, cross-account access, private destinations, redirects, oversized responses, expiry ambiguity and worker failure.
- Verify registry terms and availability before enabling. No paid API required for the candidate.
- Keep all network access and email delivery disabled until operator approval and controlled tests.
