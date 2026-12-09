# Live audit integration gates

The offline audit and report modules do not perform network I/O. The existing isolated checker uses HEAD and returns bounded monitoring metadata. Do not add unrestricted GET requests to the API or customer worker.

Before live audits, design a separately reviewed isolated operation with exact approved targets, pinned public IPv4, existing egress controls, no redirects, verified TLS, hard wall-clock deadline, bounded response bytes, no decompression or subresource fetching, HTML content-type validation, and fixed-schema output. Do not return raw HTML or arbitrary headers to the API. Missing or truncated input must be reported as unavailable, not a failed check.

Test private/mixed DNS, redirects, slow responses, oversized bodies, malformed HTML, revocation, tenant isolation and resource budgets. Keep audit scheduling disabled until the actual server isolation and deployment rollback are verified. Reports must distinguish measured findings from recommendations and avoid implying security certification or AI ranking predictions.
