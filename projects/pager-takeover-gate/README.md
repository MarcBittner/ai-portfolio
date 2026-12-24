# Pager Takeover Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pager-takeover-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
![Any OpenAI-compatible model](https://img.shields.io/badge/model-OpenAI--compatible-555)

A small reliability team wants to take the on-call pager over from product teams. A quiet pager looks
safe, but it may only mean that nothing noticed the outage. This app replays every alarm over the last
quarter, shows which outages would have woken somebody, and says which services the team can take now.

**Live demo: [pager-takeover-gate-demo.tanglement.dev](https://pager-takeover-gate-demo.tanglement.dev)**

All services, incidents and numbers are invented.

![The board with the plan for this sprint and one line per service](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pager-takeover-gate/docs/screenshot.png)

## Try it

1. Read the board. The pager rang 19 times, and in 5 of 12 incidents nobody was paged in time. SRE can take **time-clock** and **dev-environments**.
2. Open **med-pass**. In INC-2107 one site group could not save doses. The alarm looked at the total, which peaked at 5.83 % and needed 10 %. A community reported it after 41 minutes.
3. Press **Suggest a monitor**, then **Add to the file and replay**. The incident now pages within the limit of 10 minutes.
4. Press **Next: INC-2152** and do the same. The alarm for that one had fired, but only into a chat channel. Then press **Every incident pages in time. See the new plan**.
5. The plan now takes **med-pass** and drops **time-clock**, because both would need 25 hours a week and SRE has 24. Set **First-line hours SRE can give a week** to 25, press Enter, and all three fit.

## Screens

| Screen | What it does |
|---|---|
| Board | The plan, the limits behind it, what one repair would change, and a verdict with its reason for each service |
| Service | Incidents, what each monitor did in them, the signal as a chart, and the Terraform file to edit and replay |
| Use your own data | The same replay for your Terraform, metrics CSV and incidents CSV |

**Download handover note** writes the decision, the open points and the rules as Markdown.

## How the AI is kept honest

- **The replay decides, not the model.** A suggested monitor must page inside the limit and ring falsely at most three times in the quarter. Otherwise it is refused.
- **One second chance.** The model gets the reason for the refusal and may answer once more. The screen shows each refusal.
- **Code writes the Terraform.** The model gives a query, a title and a reason. The pager and runbook come from the service's own file, and characters that could break out of the text are removed.
- **No resident in an alert.** A monitor that groups by a resident, or names one in its text, is refused. Series tags that identify a resident are left out of the prompt.
- **It works without a model.** A rule then tries every metric of the service, whole and per group. The screen says which of the two wrote the answer.

![One incident, the signal the new monitor sees, and the file](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pager-takeover-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React app, keeps the edits] -->|files, roster, own CSV| A[FastAPI]
  A --> T[Terraform reader] --> Q[Monitor query evaluator]
  M[(One-minute metrics and incidents)] --> Q
  Q --> R[Replay and verdict] --> P[Plan]
  R --> S[Suggestion]
  S <-->|optional| L[OpenAI-compatible model]
  S -->|checked by| R
```

## Stack

| Layer | Choice |
|---|---|
| Replay | Python 3.11, NumPy, python-hcl2 |
| API | FastAPI, Pydantic |
| Screen | React 18, TypeScript, Vite, plain SVG |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Python 3.11 and Node 22.

```bash
(cd web && npm ci && npm run build && npm test)
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
export LLM_GATEWAY_URL=...   # optional, the address before /v1/chat/completions
PYTHONPATH=src python -m uvicorn pagergate.main:app --port 8080
```

## Technical details

- **Queries:** Datadog metric monitors with `avg`, `sum`, `min` or `max` over a window, scopes, grouping, arithmetic, `.as_count()`, `.as_rate()` and `default_zero()`. It also reads recovery thresholds, `evaluation_delay`, `require_full_window` and `notify_no_data`. Ratios of counts are summed before they are divided.
- **What it cannot read:** other monitor types, functions such as `anomalies()`, and `for_each`. Such a monitor blocks the takeover, because unknown is not the same as quiet.
- **Rules:** a page within 10 minutes for tier 1, 20 for tier 2, and 60 working minutes for tier 3. At most one false page a week for each service. Tier 1 and 2 need four people in the rotation.
- **Plan:** every combination of ready services is tried against the hours and nights allowed.
- **Privacy:** edits live in the browser tab. The server stores no upload. With a model connected, **Suggest a monitor** sends it metric names, tags, summary numbers and the incident text.
- **Limits:** a threshold is fitted to one quarter and says nothing about failures that have not happened. Evaluation is once a minute. Downtimes and repeat notifications are not modelled. An upload may hold 2 MB for each CSV and 100 days.
- **Tests:** replay cases worked out by hand, refusals of bad model answers, broken files and uploads, and the path above.
- **Not included:** sign-in, a connection to Datadog or AWS, and applying the Terraform.
