# Pager Takeover Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pager-takeover-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
![OpenAI API, optional](https://img.shields.io/badge/model-OpenAI--compatible-555)

A small reliability team wants to take the on-call pager over from product teams. A quiet pager looks
safe, but it may only mean that nothing noticed the outage. This app replays the alarms over the last
quarter's incidents, shows which ones would have paged somebody, and says which services the team can take now.

**Live demo: [pager-takeover-gate-demo.tanglement.dev](https://pager-takeover-gate-demo.tanglement.dev)**

All services, incidents and numbers are invented.

![The board with the plan for this sprint and one line per service](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pager-takeover-gate/docs/screenshot.png)

## Try it

1. Read the board. The pager rang 19 times, and in 5 of 12 incidents nobody was paged in time. SRE can take two services.
2. Press **See why med-pass is not ready**. In INC-2107 one site group could not save doses. The alarm watched the total, which peaked at 5.83 % and needed more than 10 %. A community called after 41 minutes.
3. Press **Suggest a monitor**, then **Add to the file and replay**. The incident now pages after 3 minutes. The limit is 10.
4. Press **Next: INC-2152** and do the same. Its alarm had fired, but only into a chat channel. Press **Every incident pages in time. See the new plan**.
5. The plan now takes **med-pass** and **dev-environments**, and **time-clock** has to wait: all three need 25 hours a week and SRE has 24. Set **First-line hours SRE can give a week** to 25, press Enter, and all fit.

## Screens

| Screen | What it does |
|---|---|
| Board | The plan, its limits, what one repair would change, and a verdict with its reason for each service |
| Service | Incidents, what each monitor did in them, the signal as a chart, and the Terraform file to edit and replay |
| Use your own data | The same replay for one service of yours. **Fill in a small example** shows the format |

**Download handover note** writes the decision and open points as Markdown.

## How the AI is kept honest

- **The replay decides, not the model.** A suggested monitor must page inside the limit and ring falsely at most three times in the quarter. Otherwise it is refused.
- **One second chance.** The model gets the reason and may answer once more. The screen shows refusals.
- **Code writes the Terraform.** The model gives a query, a title, a reason and whether silence should ring. The runbook link comes from the service's file, and so does the pager, else `@pagerduty-sre`. Characters that could break out are removed.
- **No resident tag in an alert.** A monitor that groups or filters by a resident tag, or prints one in its text, blocks the takeover. It goes by tag names such as `resident_id`; a name typed by hand is not seen. The same tags stay out of the prompt.
- **It works without a model.** A rule then tries the metrics, whole and per group. The screen says which of the two wrote the answer. If no metric moved clearly, it suggests nothing.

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
cd web && npm ci && npm run build && npm test && cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests && python -m pytest -q
# optional: export LLM_GATEWAY_URL with the address before /v1/chat/completions
PYTHONPATH=src python -m uvicorn pagergate.main:app --port 8080
```

## Technical details

- **Queries:** Datadog metric monitors with `avg`, `sum`, `min` or `max` over a window, scopes, grouping, arithmetic, `.as_count()`, `.as_rate()` and `default_zero()`. Also `critical_recovery`, `evaluation_delay`, `require_full_window`, `notify_no_data`.
- **Not read:** other monitor types and functions, `for_each`. They block the takeover.
- **Rules:** a page within 10 minutes for tier 1, 20 for tier 2, and 60 working minutes for tier 3. An alarm still open from up to 6 hours before counts. At most one false page a week for each service. Tier 1 and 2 need four people in the rotation.
- **Plan:** each combination of ready services is tried against the hours and nights allowed.
- **Privacy:** edits live in the browser tab. The server stores no upload. With a model connected, **Suggest a monitor** sends metric names, tags, summary numbers, what the monitors did, and the incident text.
- **Limits:** a threshold fits one quarter, not future failures. Downtimes and repeat notifications are left out. An upload may hold 2 MB a CSV, 100 days, one million values and 40 monitors. After 25 seconds of model silence the rule takes over.
- **Tests:** hand-worked replay cases, bad model answers, hostile uploads, and the path above.
- **Not included:** sign-in, a connection to Datadog or AWS, and applying the Terraform.
