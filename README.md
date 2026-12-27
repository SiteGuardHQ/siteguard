# SiteGuard

**Free, open-source website monitoring for developers and businesses.**

[![SiteGuard checks](https://github.com/SiteGuardHQ/siteguard/actions/workflows/monitor.yml/badge.svg)](https://github.com/SiteGuardHQ/siteguard/actions/workflows/monitor.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Monitor website availability, TLS certificate expiry and response times with a self-hosted CLI, API and dashboard. Keep control of your monitoring data without a required subscription.

**[Visit the SiteGuard website](https://siteguardhq.github.io/siteguard/)** · **[Try the interactive demo](https://siteguardhq.github.io/siteguard/dashboard.html)**

The browser demo uses simulated data; real monitoring is available through the self-hosted software.

[Quick start](#quick-start) · [Docker](#docker-quick-start) · [Contribute](CONTRIBUTING.md) · [Support SiteGuard](SUPPORT.md)

## Current features

- HTTP status and availability checks
- TLS certificate validation and expiry warnings (30 days)
- Response time measurements
- JSON reports and failure exit codes
- Automated checks and unit tests with GitHub Actions
- Local SQLite history and optional Discord alerts
- Local API and dashboard with response-time history and health filters
- Docker Compose setup for self-hosting

## Quick start

The command-line monitor requires Python 3.10 or newer and no third-party packages.

```sh
git clone https://github.com/SiteGuardHQ/siteguard.git
cd siteguard
python siteguard.py
```

Edit `sites.json` to list HTTP(S) URLs you are authorized to monitor. Results are written to `report.json`. An unhealthy result produces exit code 1.

For development setup and tests, see [Contributing](CONTRIBUTING.md).

## GitHub Actions

Public GitHub Actions runs use the dedicated [public demo fixture](.github/fixtures/public-monitor-sites.json), not the `sites.json` used by the local CLI and Docker Compose. Treat workflow logs and artifacts as public. Keep private monitoring targets and credentials out of committed configuration; monitor private targets only on your own installation.

The workflow requests checks every 15 minutes and supports manual runs. Download the JSON report from the workflow artifacts. Scheduled runs can be delayed or disabled by GitHub; this is not an SLA-backed monitoring service.

## History and alerts

Local runs append snapshots to `history.jsonl`. GitHub-hosted runs start fresh and upload individual snapshots as artifacts; there is no persistent hosted database yet. Do not put credentials or private URLs in public configuration or reports.

The bundled public GitHub Actions workflow uses the repository secret `DISCORD_WEBHOOK_URL` for scheduled or manually triggered alerts about the fixed public demo target only. To receive alerts for your own targets, run the local CLI or Docker Compose with your local `sites.json` and supply `DISCORD_WEBHOOK_URL` in your local environment (or Compose `.env`). Alerts repeat on each run with an unhealthy check or certificate warning; incident deduplication is not implemented yet.

## Local API

Install optional API dependencies with `python -m pip install -r requirements.txt`. Run `python siteguard.py` to populate the local SQLite database, then start `python -m uvicorn api:app --host 127.0.0.1 --port 8000`. Open http://127.0.0.1:8000/docs for interactive API documentation. The API requires SITEGUARD_API_TOKEN (at least 32 characters) in its environment. Use the Bearer authorization scheme. Do not expose it publicly. SQLite persists locally, not across GitHub-hosted runs. The CLI itself still requires no third-party dependencies.

## Local dashboard

With the API running on 127.0.0.1:8000, open another terminal and run `cd dashboard`, `npm ci`, then `npm run dev` (Node.js 22 recommended). Open http://127.0.0.1:3000. The dashboard refreshes every 30 seconds and supports website search, health filters, response-time history and sampled availability across up to 100 snapshots. Observed incidents are healthy-to-unhealthy transitions, not a complete incident log. The dashboard data route requires HTTP Basic credentials (username owner, password from SITEGUARD_OWNER_PASSWORD, at least 20 characters). Set both SITEGUARD_API_TOKEN and SITEGUARD_OWNER_PASSWORD in the dashboard process environment. Do not expose it publicly.

## Docker quick start

Install Docker with Compose. Generate two independent random secrets using `python -c "import secrets; print(secrets.token_urlsafe(48))"` twice. Copy `.env.example` to `.env` and fill in both values. Never commit or share `.env`. Then run `docker compose up --build -d` from the repository root. Open http://127.0.0.1:3000. The monitor runs immediately and waits 15 minutes between runs; a named volume preserves data. Stop with `docker compose down` (do not add `-v` unless you want to delete history). The services are bound to localhost and are not suitable for public deployment until HTTPS, rate limiting and further security review are complete.

## Roadmap

- Persistent hosted history, incident deduplication and email notifications
- Authenticated hosted API and dashboard
- Optional hosted monitoring service

The current version includes a self-hosted CLI, API and dashboard. Customer features are experimental; this is not a production SaaS platform.

## Support SiteGuard

SiteGuard is free and open source. [Sponsor SiteGuard on GitHub](https://github.com/sponsors/SiteGuardHQ) to support its continued maintenance and development. See our [sponsorship tiers](SUPPORT.md) and [contribution guidelines](CONTRIBUTING.md). Sponsorship is voluntary and separate from any hosted monitoring service.

### Sponsor recognition

See our [sponsor recognition page](SPONSORS.md) for recognition benefits and privacy policy. Gold and Business Sponsor logos will be displayed here with permission once eligible sponsors join.

No sponsors are listed yet. You can help today by starring the repository, reporting bugs or contributing improvements.

## License

MIT.
