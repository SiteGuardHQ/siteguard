# Contributing to SiteGuard

Fork the repository, create a branch and submit a focused pull request describing the problem, solution and tests.

Use Python 3.12 and Node.js 22 for consistency with container builds.

```sh
python -m pip install -r requirements.txt httpx httpx2
python -m unittest discover -s tests
cd dashboard
npm ci
npm run build
```

Mock external network requests in tests. Never commit credentials, private URLs, databases or environment files. Keep experimental customer features disabled outside controlled tests.

Report ordinary bugs with reproduction steps and sanitized logs. For security vulnerabilities, use private vulnerability reporting if enabled or request a private contact channel without publishing exploit details.

Contributions are provided under the MIT license.
