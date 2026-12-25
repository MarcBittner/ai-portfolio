# Operational readiness review for a service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://operational-readiness-review-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team about to launch a service needs to know what is missing before customers find out. This
app scores the service against a checklist, links each gap to past incident reports, and replays
an incident back to the gap behind it.

**Live demo: [operational-readiness-review-agent.demo.tanglement.ai](https://operational-readiness-review-agent.demo.tanglement.ai)**

The services, incident reports and telemetry are invented, and changes are simulated.

![A readiness review with its score and checklist](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/operational-readiness-review-agent/docs/main.webp)

## Try it

1. Press **Edge function runtime**. It reads not ready, with the launch blockers marked. Press an evidence chip to open the part of the service description it names.
2. Under the proposed changes, press **Approve** on one. The result is marked simulated and appears in the audit log.
3. Open **Error budget** and press **Realtime fan-out**. The budget policy is red.
4. Open **Incident replay**, press **Sign-ins failing right after a release**, then **Investigate**. It names a bad release, proposes a rollback for approval and shows the matching readiness gap.
5. Press **Runtime CPU alert during a planned load test**, then **Investigate**. No action is proposed. **Scorecard** shows the offline evaluation.

## Screens

| Screen | What it does |
|---|---|
| Review | Score, checklist with evidence, proposed changes and audit log |
| Error budget | Proposed service level targets, the budget policy and burn-rate alert rules |
| Gaps and patterns | Gaps linked to incident reports, and gaps repeated across services |
| Incident replay | Metrics, tool steps, cause scores, verdict and actions that wait for approval |
| Scorecard | The evaluation on the invented cases |

## How the AI is kept honest

- **Code decides and the model phrases.** Check results, scores, budgets and verdicts are computed. The model writes only a short summary. Limit: the summary can still misdescribe those results.
- **Some made-up details get the summary dropped.** A check id in capitals, a listed hyphenated service id, or digits that are not in the facts bring back a summary written by code. Limit: names as the page shows them, number words, digits inside check ids and wrong pairings can pass.
- **Error budgets are arithmetic.** The service tier sets the target, and the good and total counts for 30 days give what is left. Limit: the counts are invented.
- **Changes wait for approval.** A rollback, a launch hold or a ticket batch is a proposal until someone approves it. Limit: there is no sign-in, so anyone on the page can approve.
- **Hostile log lines are screened.** A line matching the screen's patterns is left out of the evidence. Variant 1 of a replay plants one. Limit: other wording gets past the patterns.

![An incident verdict tied to its readiness gap](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/operational-readiness-review-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Checklist and budgets] --> D[Sample services]
  A --> L[BM25 linking] --> P[Incident reports]
  A --> I[Incident replay] --> S[Generated telemetry]
  A -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, pydantic, served by uvicorn |
| Page | One static HTML page with its own script |
| Search | BM25 ranking written in the project |
| AI | An optional model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/operational-readiness-review-agent
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/python -m orr.evaluate
.venv/bin/uvicorn orr.api:app --port 8000
```

## Technical details

- **Linking:** many checks have a written query, ranked against the incident reports with BM25. The queries and match threshold were tuned on these same reports.
- **Verdict:** a failed launch blocker means not ready. Otherwise a gap or a score under 85 means ready with conditions.
- **Budget policy:** by the share left, to one decimal: above 50% ships as usual, above 25% reviews risky changes, above zero allows only fixes and reliability work, and at zero or below releases stop.
- **Escalation:** if the top cause scores under 0.6, or leads the next only narrowly, the replay pages a person instead of proposing a change.
- **Audit log:** each entry stores a hash of the one before, so editing an earlier entry shows. Entries cut from the end do not. The log is in memory.
- **Storage:** runs are in memory, the latest 60.
- **Model input:** with a gateway set, pressing the summary button sends the facts and your network address to it.
- **Evaluation:** the data is generated by this project, so passing shows the rules still work, not accuracy on real incidents.
- **Not included:** no live monitoring, no real tickets or rollbacks.
