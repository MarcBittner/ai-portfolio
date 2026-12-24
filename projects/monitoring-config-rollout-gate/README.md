# Dynatrace Onboarding Rollout Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://monitoring-config-rollout-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A platform team gets requests to put services under Dynatrace monitoring. A small mistake in the
settings means an outage pages nobody, or a card number is stored in the logs. This app checks
each request before it goes live and writes the change record for the ones that pass.

**Live demo: [monitoring-config-rollout-gate-demo.tanglement.dev](https://monitoring-config-rollout-gate-demo.tanglement.dev)**

The services, teams and log lines are invented, and no Dynatrace tenant is connected.

![Onboarding queue with a blocked service and its failed standards checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/monitoring-config-rollout-gate/docs/queue.webp)

## Try it

1. Open the page. **Onboarding queue** says 4 of 6 services cannot roll out, and **checkout-api** is selected and marked blocked.
2. Read **Standards checks**. Three rows fail: the management zone has no environment rule, slowdowns wait 30 minutes against a limit of 10, and card numbers have no masking rule.
3. Press **Mask this line** under **Log masking**. The e-mail address is replaced, the card number is not, and the result says `leaks card`.
4. Press **Apply all fixes**. The service turns to `ready to roll out`. Press **Mask this line** again and the result says `clean`.
5. Press **Export change record** to get the rollout steps, rollback, test results, settings and queries in one document.

## What it does

| Part | What it does |
|---|---|
| Onboarding queue | Six requests, each with a tier, an availability target, an on-call channel and the sensitive data its logs carry |
| Standards checks | Eight checks on zone scope, owner tag, severity routing, paging delay, channel, SLO target, masking and viewer access, each with a **Fix** button |
| Problem replay | Five sample problems run through the alerting rules, showing who is paged and at which minute |
| Log masking | Sample lines, plus a box for your own, passed through the masking rules |
| Settings as code | YAML for the zone, auto-tag, alerting profile, SLO, masking rules and access policy |
| DQL | Queries to troubleshoot errors and to look for e-mail addresses after rollout |

## Why it is built this way

**Settings are tested by their effect, not read by eye.** A replayed staging problem shows that a zone without an environment rule reaches the production on-call. The limit: five fixed problems, not your incident history.

**The standard depends on the service tier.** A problem that closes inside the tier's allowed delay is not expected to page, so a short blip does not fail a low tier service. The limit: the delays and SLO floors are examples in `standards.py`.

**A blocked request gets no change record.** The export answers with status 409 until the checks, the replay and the masking tests pass. The limit: it gates this app's export, not a real deployment pipeline.

**Fixes leave the submitted request alone.** They are applied to a copy and sent with each call, so **Reset to submitted** restores the original and one visitor does not change what another sees. The limit: edits are lost on reload.

![Replay of sample problems with one severity that pages nobody](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/monitoring-config-rollout-gate/docs/replay.webp)

## Architecture

```mermaid
flowchart LR
  R[Onboarding request] --> C[Standards checks]
  R --> P[Problem replay]
  R --> M[Masking tests]
  C --> G{All pass?}
  P --> G
  M --> G
  G -- yes --> E[Change record with YAML and DQL]
  G -- no --> F[Fix and check again]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11, FastAPI, Pydantic |
| Settings output | PyYAML |
| Page | One HTML file with plain JavaScript |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/uvicorn monconfig.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

No data leaves the app and nothing is stored. A typed log line is limited to 500 characters, processed in memory and returned. The settings use Dynatrace schema names such as `builtin:alerting.profile`, but the field shapes are simplified and have not been applied to a tenant. The access policy block is illustrative. The card pattern matches 13 to 16 digits with no checksum, so it can also mask other long numbers. There is no model in this app: the checks are fixed rules. The tests in `tests/test_gate.py` cover the queue, the fixes, the staging replay, the blocked export and the masking box.
