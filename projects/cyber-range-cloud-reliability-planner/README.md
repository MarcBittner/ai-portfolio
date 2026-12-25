# Cyber Range Reliability Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cyber-range-cloud-reliability-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

Security teams practise on cyber ranges: short-lived groups of cloud machines built for a scheduled
exercise. When a build fails or runs slow, the exercise starts late. This app works out the likely
cause and checks whether the next exercise will fit.

**Live demo: [cyber-range-cloud-reliability-planner.demo.tanglement.ai](https://cyber-range-cloud-reliability-planner.demo.tanglement.ai)**

All telemetry, exercises and prices are invented.

![An investigation with each explanation confirmed or ruled out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cyber-range-cloud-reliability-planner/docs/main.webp)

## Try it

1. Press **1. Investigate a failed range build**. Checks under six explanations are ticked or crossed, and one explanation is confirmed: a bad image release. Press an E chip to see the query and result.
2. Press **2. Pin the old image (needs approval)**. On a fresh page, the app's first try without approval is refused; it then records an approval and runs the change. Spin-up time recovers in the charts.
3. Press **3. Investigate a false alarm**. A test range is failing but real builds are healthy, so the verdict is no action.
4. Press **4. Try a wrong action (blocked)**. During a provider zone failure, a request for more quota fails a pre-check and cannot be approved.
5. Press **5. Check exercise readiness**, then **With waves of 8**. All 72 ranges at once do not fit; in waves they do.

## What it does

| Part | What it does |
|---|---|
| Incident | Six invented incidents, each with charts for both clouds |
| Investigation | Six explanations, their checks, a verdict, a handoff summary and runbook steps |
| Evidence | The query and result behind a chip |
| Error budget and cost | Burn rate, budget used and the money wasted in the alerting cloud |
| Mitigation | Propose, approve and execute a change, with an audit log |
| Exercise readiness | Quota, zones and build time per cloud |
| Eval | Scores the investigator on generated incidents |

## How the AI is kept honest

- **Code picks the cause.** A cause is named when one confirmed explanation scores above the other confirmed ones. A model, when used, only words the handoff summary. The limit: the thresholds are tuned to this invented data.
- **A model summary's digits are checked against the facts.** The limit: signs and leading points are ignored, a clock time's digits count, and words are not checked.
- **Each check links to evidence.** The link opens the query and result. The queries are text: nothing runs them against a real system, and a check that weighs two signals links to one.
- **Running a change takes a recorded approval.** Without one the request gets HTTP 409, and an approval is removed once its change has run. The limit: there is no sign-in, so anyone who can call the service can approve.
- **Unsure means escalate.** When an alert has fired and no explanation is confirmed, or the top two tie, the app names no cause and asks for a person. The test cases for this are all weak quota incidents.

![A wrong action blocked by a pre-check, with the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cyber-range-cloud-reliability-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> T[Seeded telemetry]
  A --> I[Investigator]
  I --> T
  I --> R[Runbook search]
  A --> C[Pre-checks, approvals, capacity]
  A -->|facts and visitor address, optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic |
| Page | One static HTML page with inline SVG charts |
| Data | Generated in memory from a seed |
| Search | BM25 over runbook sections |
| AI | An optional chat-completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and a built-in eval |

## Run it

Needs Python 3.11 or newer and a shell.

```bash
cd projects/cyber-range-cloud-reliability-planner
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Open http://127.0.0.1:8071.

## Technical details

- **Investigation:** the checks look at signals against a baseline or a fixed limit, the order of changes, config differences and log lines.
- **Changes:** execution is simulated. A change that passes its pre-checks but misses the cause shows no recovery; the alert-tuning change does not test its new rule and always answers that the alert would not have paged.
- **Eval:** 84 incidents, the six shown plus generated variants and weak cases. The generators were written with the investigator, so it guards against regressions; it is not a benchmark.
- **Privacy:** with the model on, the computed facts and the visitor's address go to the gateway. The request sends no API key and no model name.
- **State:** approvals and audit logs are in memory, for up to 300 sessions, and are lost on restart.
- **Capacity:** the exercise plan, quotas and wave timing are fixed. The button labelled as a zone down takes two of three zones from one cloud.
- **Limits:** telemetry is shaped, not recorded. Thresholds, quotas and unit prices are assumptions.
