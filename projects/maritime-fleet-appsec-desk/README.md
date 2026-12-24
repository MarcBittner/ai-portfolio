# Security desk for a shipping fleet's software

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://maritime-fleet-appsec-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Ships, shore servers and staff screens share software that attackers would like to reach. This
desk maps the risks, reviews a new design, tests a practice system and puts the test and
scan findings in order with a deadline for each.

**Live demo: [maritime-fleet-appsec-desk.demo.tanglement.ai](https://maritime-fleet-appsec-desk.demo.tanglement.ai)**

The fleet, its code and every finding are invented. No real system is scanned.

![The fleet's services ordered by open risk](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maritime-fleet-appsec-desk/docs/main.webp)

## Try it

1. Press **1. Threat-model the fleet**. You see seven services, the satellite uplink gateway first.
2. Press **2. Review a new design**. The command relay design gets HOLD, with a question for its author for each finding.
3. Press **3. Review the code and probe the API**. You get ten code findings and eight confirmed probes. Press **Try an out-of-scope request**: it is refused.
4. Press **4. Tune the CI/CD gate** and see BLOCK. Then press **Run baseline (all tuning off)**: it passes and only reports.
5. Press **5. Triage, decide and check the eval**. Pick close, leave the evidence empty and press **Record decision**: refused.

## Screens

| Screen | What it does |
|---|---|
| Architecture & threat model | Trust zones, data flows and a risk list per service, with a CSV download |
| Design review | Checks three sample designs and names the pattern to use |
| Code & API assessment | Reads bundled sample code and probes a simulated API |
| CI/CD scanners | Shows what tuning changes, and reviews two sample workflows |
| Triage & eval | Ranked findings, decisions, deadlines and scores against answer keys |

## How the AI is kept honest

- **Verdicts, scores and deadlines come from code.** The model only words notes. The rules read declared facts, so a wrong fact can give a wrong verdict.
- **Model notes get a number check.** It compares figures of two or more digits with the facts. Figures put in the wrong place and wrong wording can pass.
- **The probes go to a simulator inside the app.** A guard checks host, method and route and counts a budget of 80 requests. It is no sandbox for real targets.
- **Accepting a risk needs a reason, an approver and an expiry of up to 90 days.** The owning team's full name is refused as approver. The name is typed and not verified.
- **Scanner results are a labelled model of one change.** They show what each tuning step is meant to change, not how a real scanner performs.

![The CI gate blocking a change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maritime-fleet-appsec-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Threat and design rules]
  A --> R[Code and CI rules]
  A --> G[Scope guard] --> S[Simulated fleet API]
  R --> T[Triage register]
  S --> T
  A -->|reviewer note| M[Model gateway] --> C[Number check] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script |
| Storage | in memory, decisions in the browser page |
| AI | An external model gateway, or a note written by rules |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Code review:** a small data-flow analysis over four bundled files, with ten rules and six cleared look-alikes.
- **Probes:** the confirmed blackbox probes are paired with control requests.
- **Workflow review:** text patterns, not a YAML parser. The page reviews its two samples; your own file goes through the API.
- **Model use:** set `LLM_GATEWAY_URL`. Without it the notes come from rules and say so.
- **Priority:** severity score times exposure times how critical the service is. Deadlines are set by severity.
- **Eval:** the detectors and answer keys were written together, so it guards against regressions and is not a benchmark.
- **Not included:** real scanning, sign-in, saved decisions and uploading your own code.
