# Security policy

Please report vulnerabilities privately through GitHub:
**[Report a vulnerability](https://github.com/vlebo/meatproxy/security/advisories/new)** (Security tab → "Report a
vulnerability"). Please do not open a public issue.

Include what you found, how to reproduce it, and its impact. We'll acknowledge within a few days. Please don't
access other people's data, degrade the service or publicly disclose before a fix is available.

In scope: the community app (`backend/`, `frontend/`). The HaaS "API" is satire, but real bugs in its
code are welcome too.

Hardening summary: see `docs/architecture.md` (authentication, CSRF, sanitization, rate limits, headers).
