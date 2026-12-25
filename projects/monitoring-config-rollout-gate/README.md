# Checking a service's monitoring settings before they go live

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://monitoring-config-rollout-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A platform team gets requests to put services under monitoring. A small mistake in the settings can
mean an outage pages nobody, or a card number is stored in the logs. This app checks each request
and writes the change record for the ones that pass.

**Live demo: [monitoring-config-rollout-gate-demo.tanglement.dev](https://monitoring-config-rollout-gate-demo.tanglement.dev)**

The services, teams and log lines are invented, and no monitoring system is connected.

![A blocked service with its failed checks and replayed problems](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/monitoring-config-rollout-gate/docs/main.webp)

## Try it

1. The **Onboarding queue** says 4 of 6 services cannot roll out, and checkout-api is shown as blocked.
2. Read **Standards checks**. Three fail: no environment rule, slowdowns wait 30 minutes against a limit of 10, and no masking rule for card numbers.
3. Press **Mask this line**. The e-mail address is replaced, the card number is not, and the result says it leaks card.
4. Press **Apply all fixes**, then **Mask this line** again. The service is ready to roll out and the line is clean.
5. Press **Export change record** for the rollout steps, rollback, test results, settings and queries.

## What it does

| Part | What it does |
|---|---|
| Onboarding queue | Six requests with their team, tier and readiness |
| Standards checks | Eight checks on zone, owner tag, severity routing, paging delay, channel, SLO target, masking and viewer access, with a **Fix** button on each failure |
| Problem replay | Five sample problems run through the alerting rules: who is paged and at which minute |
| Log masking | Sample lines and a line of your own, passed through the masking rules |
| Settings as code | YAML for the zone, tags, alerting profile, SLO, masking rules and access policy |
| DQL | Two sample log queries, one for errors and one for lines that contain an at sign |

## Why it is built this way

- **Settings are tested by what they do.** A replayed staging problem shows that a zone with no environment rule reaches the production on-call. Limit: five fixed problems, not your incident history.
- **The standard depends on the service tier.** A problem that closes inside the tier's allowed delay is not expected to page. Limit: the delays and SLO floors are example values.
- **A blocked request gets no change record.** The export answers with status 409 until the checks, the replay and the masking samples pass. Limit: it gates this export, not a deployment pipeline.
- **Fixes leave the submitted request alone.** They are applied to a copy, and **Reset to submitted** restores the original. Limit: fixes are lost on reload.

![The same service after all fixes, ready to roll out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/monitoring-config-rollout-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> C[Eight checks]
  A --> R[Problem replay]
  A --> M[Log masking]
  C --> G{All pass?}
  R --> G
  M --> G
  G -->|yes| E[Change record]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python, FastAPI, Uvicorn, Pydantic |
| Settings | PyYAML |
| Page | One static HTML page with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer with venv.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn monconfig.api:app --port 8080    # http://127.0.0.1:8080
```

## Technical details

- **Card pattern:** 13 to 16 digits, joined directly or by single spaces or dashes, with no checksum. A card number with other spacing can pass, as can one touching a letter or underscore. Other long numbers can be masked.
- **What "clean" means:** the patterns for the data types the service declares find no match. It is not proof that a line holds no sensitive data.
- **Settings:** the YAML is simplified and has not been applied to a real system.
- **Input:** a typed log line is limited to 500 characters.
- **Not included:** a model, saved edits, sign-in or a connection to any monitoring system.
