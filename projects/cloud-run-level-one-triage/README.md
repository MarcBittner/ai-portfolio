# Level one triage for services on Cloud Run

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-run-level-one-triage.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An alert arrives and someone on call has to decide whether it matters, what broke and who to wake. This app does that first pass and writes a short hand-off note.

**Live demo: [cloud-run-level-one-triage.demo.tanglement.ai](https://cloud-run-level-one-triage.demo.tanglement.ai)**

The telehealth platform and its traffic are invented.

![One alert with its severity and latency](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-run-level-one-triage/docs/main.webp)

## Try it

1. **Patients wait to join video visits** is open when the page loads. The average wait is inside the target, the p99 is far outside it, and the named cause is **Cloud Run cold starts**.
2. Press **Write the incident summary**. A note appears, and under it a line saying who wrote it.
3. Press **Refill requests are failing**. It is SEV1, the cause is a bad new revision, and you see a rollback command and the **PagerDuty event this would send**.
4. Press **Three-minute error spike, already over**. The page reads **No page needed**.
5. Press **A deploy and a database slowdown at once**, then **Run the eval**. The first says the cause is not proven. The second shows 18 of 18 replays reaching the expected call.

## What it does

| Part | What it does |
|---|---|
| **Alerts** | Lists six invented incidents. |
| Verdict card | Shows severity, service, the finding and who is paged. |
| **Latency while it was happening** | Shows average, p50, p95, p99, errors and a six-hour chart. |
| **Does it page? Error budget burn (99% objective)** | Shows three burn rules with their long and short windows. |
| **What broke? Each cause scored against evidence** | Scores four causes and lists the evidence lines, when a page or ticket is raised. |
| **Proposed fix (shown, not run)** | Shows a Terraform change or a command, when a cause is proven. |
| **Run the eval** | Replays the six incident types on traffic from three other seeds. |

## How the AI is kept honest

- **Code decides and the model writes.** Severity, routing and cause come from rules in [triage.py](src/l1triage/triage.py). The model writes the summary note. The limit: the rules were written for these incident types.
- **A page needs a long and a short window over the limit.** The three-minute spike in the list does not page. The limit: windows are measured back from the end of the six hours of data, not from the incident.
- **A summary that fails a check is swapped for a template.** The check looks for the service name, for new groups of digits and for another cause's name. The limit: a number in words passes, so does a cause described in other words.
- **A page or ticket without a proven cause says so.** A cause needs a score of 0.60 and a clear lead over the next one. If none passes, no fix is proposed and the route asks for the incident commander too. The limit: the scores are hand-set weights, not probabilities.

![The scored causes and the proposed fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-run-level-one-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> T[Triage rules]
  T --> S[Generated request data]
  A --> M[Summary writer and check]
  M -. optional .-> G[Model gateway]
  A --> E[Replay eval]
  E --> T
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its own script and chart |
| State | In memory |
| Model | Optional, through a model gateway |
| Packaging | Dockerfile |
| Tests | pytest |

## Run it

Needs Python 3.11+.

```bash
cd projects/cloud-run-level-one-triage
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn l1triage.api:app --app-dir src --port 8080
```

Then open http://localhost:8080.

## Technical details

**Privacy.** The app has no sign-in. When `LLM_GATEWAY_URL` is set, asking for a summary sends the gateway the service name, alert title, severity, cause, p99 and error rate, plus the evidence behind a cause when one is proven. It also sends the first 64 characters of the forwarded-for header, when there is one. Without the gateway, the template writes the note.

**Data.** [sim.py](src/l1triage/sim.py) generates six hours of requests for each incident, with latency, status, cold start, revision and time in Firestore.

**Limits.**

- The app reads generated data, not real logs or monitoring.
- No command or Terraform change is run, and no PagerDuty event is sent.
- The eval replays the same incident types, so it says nothing about incidents the rules have not seen.

**Tests.** pytest checks the percentile function, that each incident reaches its known cause, the replays, severity and routing, the summary check, the fallback without a model and the API.

**Not included.** Sign-in, a database, real telemetry and real paging.
