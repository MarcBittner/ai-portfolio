# vigil

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![vigil](docs/screenshot.png)

Public observability and SOC monitoring for the whole ai-portfolio fleet and for itself: scheduled health probes, rolling availability/latency, security posture against six frameworks, alerts, and an LLM incident narrative.

**Live:** https://vigil.demo.tanglement.ai (always-on instance, probes the fleet every 60 s and keeps history on a persistent volume). Synthetic sample data; also runs on your own data.

> **Optional integrations.** OAuth sign-in, SMTP email and Twilio SMS are dormant until configured. Without credentials, verification links and alerts go to the console and the OAuth buttons stay hidden. See [What's stubbed / needs credentials](docs/DETAILS.md#whats-stubbed--needs-credentials).

## Try this

1. Open the live demo: the **Status** view needs no account and shows every demo's current state.
2. Click an app on the dashboard for its response-time sparkline and probe log.
3. Generate the **Incident AI** narrative (works offline with no keys).

## Architecture

- Async poller records probes to SQLite; a deterministic reducer derives availability/error-rate/latency.
- `security.py` scores each app's posture and maps findings to six control frameworks.
- Four tiers (guest, registered, elevated, admin) enforced server-side; scrypt passwords, sessions, rate limiting.
- **LLM reads, code decides:** status, severity and alert thresholds are deterministic Python.
- Single Docker web service, no paid external services.
- **Optional integrations, off by default:** Google/GitHub OAuth, SMTP email, Twilio SMS and a repo-scan webhook only switch on when their credentials are set; the app is complete without them.

## Run locally

```bash
cd projects/vigil
./run.sh setup
./run.sh serve   # http://127.0.0.1:8020
./run.sh test
```

## Tests

144 test functions (`tests/`); run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (API, data model, routing, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md). Specs: [docs/spec](docs/spec/).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
