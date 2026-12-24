# Canary release judge for a service mesh

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mesh-canary-judge.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A new version of a checkout service is getting a small share of real traffic. Someone has to
decide: give it more, wait, or take it back. This app compares it with the old version, says
which, writes the next steps, and waits for a person to approve.

**Live demo: [mesh-canary-judge.demo.tanglement.ai](https://mesh-canary-judge.demo.tanglement.ai)**

The sample metrics are invented and nothing touches a cluster.

![A verdict with the checks of the new version against the old](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mesh-canary-judge/docs/main.webp)

## Try it

1. Press **Clean release**. The verdict is promote. Open **2. Rollback runbook**: the traffic split moves the new version from 25% to 50%.
2. Press **New serializer doubles CPU per request**. Errors and latency are fine, but CPU per request is over twice as high, so the verdict is hold.
3. Press **Chart change drops STRICT mTLS**, a release that accepts unencrypted calls. The verdict is rollback. Open **3. Approval and audit**, choose promote and press **Approve**: it is refused.
4. Press **Peak traffic event hits both versions**, then **First 1% mesh step, too few samples**. Both say hold: one because the old version is failing too, one because 40 requests are too few.
5. Press **Errors after a one-way schema change**. The verdict is rollback, the runbook says not to roll the schema back, and the timeline marks an early catch.

## Screens

| Screen | What it does |
|---|---|
| Judge a release | Six sample releases or your own window, the verdict, the checks, charts and a change record |
| Rollback runbook | Steps and a traffic split for the verdict, and a timeline |
| Approval and audit | Approve a decision, apply it in simulation and read the audit entries |
| Eval | The judge run over 180 generated windows, by cause |

## How the AI is kept honest

- **The verdict comes from code.** Statistical tests and thresholds decide. The model only words the change record, after the verdict exists.
- **The change record gets simple text checks.** A wrong sentence can pass: one live record called extra CPU time extra latency.
- **Unencrypted traffic on the new version forces a rollback.** It triggers when its share is more than twice the old version's, and approving anything else is refused. If the old version leaks at half that rate or more, the gate does not fire.
- **A failing old version gives a hold verdict.** This applies at about six times the error budget or more, even if the new version is worse. The unencrypted gate comes first, and a person can override a hold.
- **Apply is refused until a decision is approved.** Overriding a hold needs a reason of 15 characters or more. A rollback cannot be turned into a promotion. A name of only spaces is refused, and names are not verified.

![A rollback forced by unencrypted requests](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mesh-canary-judge/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> J[Judge] --> R[Runbook and traffic split]
  J --> P[Approval and audit, in memory]
  J --> N[Change record] -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script |
| Storage | runs in memory, a session id in the browser |
| AI | An external model gateway, or a template |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m canary.evaluate
uvicorn canary.api:app --port 8040
```

The eval command rewrites `eval-report.md` and exits with 1 if it misses its floors.

## Technical details

- **Checks:** mTLS, error rate, p95 latency, CPU per request, upstream 503s and sidecar retries.
- **Order:** the mTLS gate, then a failing old version, then rollback for errors or latency with at least 150 new-version requests, then hold under 600 requests, then hold for any other failed check, else promote.
- **Own window:** JSON with 3 to 60 per-minute rows for each version.
- **Model use:** set `LLM_GATEWAY_URL`. If it is unset or the connection is refused, the record is a template. The facts and an address read from the request are sent to the gateway.
- **Audit:** entries are linked by hashes. Nothing re-checks the chain.
- **Limits:** 200 sessions in memory, and 20 change records per judged window.
- **Eval:** six causes with 30 seeds each, labelled from how each window was built. It shows the rules fit these generated causes, not real traffic.
- **Not included:** a real mesh or metrics source, running the commands, sign-in and saved history.
