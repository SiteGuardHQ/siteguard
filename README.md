# SiteGuard

Open-source HTTP availability monitoring by SiteGuardHQ.

## Current features

- HTTP status and availability checks
- TLS certificate validation and expiry warnings (30 days)
- Response time measurements
- JSON reports and failure exit codes
- Automated checks and unit tests with GitHub Actions

## Quick start

Requires Python 3.10 or newer. No third-party dependencies.

```sh
git clone https://github.com/SiteGuardHQ/siteguard.git
cd siteguard
python siteguard.py
python -m unittest discover -s tests
```

Edit `sites.json` to list HTTP(S) URLs you are authorized to monitor. Results are written to `report.json`. An unhealthy result produces exit code 1.

## GitHub Actions

The workflow requests checks every 15 minutes and supports manual runs. Download the JSON report from the workflow artifacts. Scheduled runs can be delayed or disabled by GitHub; this is not an SLA-backed monitoring service.

## History and alerts

Local runs append snapshots to `history.jsonl`. GitHub-hosted runs start fresh and upload individual snapshots as artifacts; there is no persistent hosted database yet. Do not put credentials or private URLs in public configuration or reports.

To enable Discord alerts, configure the repository Actions secret `DISCORD_WEBHOOK_URL` with a Discord webhook URL. Scheduled and manually triggered runs send alerts for unhealthy checks and certificate warnings. Alerts repeat on each affected run; incident deduplication is not implemented yet. Local runs can use the same environment variable.

## Roadmap

- Persistent hosted history, incident deduplication and email notifications
- FastAPI backend and web dashboard
- Optional hosted monitoring service

The current version is a CLI prototype, not a production SaaS platform.

## License

MIT.
