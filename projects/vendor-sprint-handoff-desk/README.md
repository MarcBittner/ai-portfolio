# Sprint Planning Checks for a Team and an Outside Vendor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vendor-sprint-handoff-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a team shares a sprint with an outside vendor, patient data can end up with the wrong
people and work can be booked before what it depends on. This app checks the plan before
anyone commits and drafts the message to the vendor.

**Live demo: [vendor-sprint-handoff-desk.demo.tanglement.ai](https://vendor-sprint-handoff-desk.demo.tanglement.ai)**

All stories and patient details are invented.

![A sample sprint plan with its failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vendor-sprint-handoff-desk/docs/main.webp)

## Try it

1. Read the brief, then press **Check the commitment**. The sample plan fails on patient data, missing acceptance criteria, order and capacity.
2. Press **Draft the message to the vendor**. The message ends with a note saying whether a model or rules wrote it.
3. Press **Apply suggested changes**. The plan is changed at once, each change is listed and the checks pass.
4. Change an owner or sprint in the table and press **Check the commitment** again.
5. Lower down, press **Review resource**. The sample lab result is blocked for its status, patient reference, date, quantity units and a social security number in a note.

## What it does

| Part | What it does |
|---|---|
| Sprint plan from the brief | A table of stories with owner, sprint, dependencies and an acceptance tick box |
| Check the commitment | Lists each failed rule and the points booked per sprint |
| Draft the message to the vendor | A short note about the problems, plus up to six proposed changes |
| Review resource | Checks one lab result in the FHIR health data format |

## How the AI is kept honest

- **Rules decide, the model only writes.** The checks are plain code, and the model is given only the problem sentences to turn into a message. The limit: its text is not checked, and it can leave a problem out.
- **Patient data work with the vendor is flagged.** A scheduled story tagged `phi` that the vendor owns fails the check. The limit: the check trusts the tags, and skips the backlog.
- **The page says who wrote the message.** A note under it names the model, or says rules wrote it. The limit: some bad gateway replies or addresses cause a server error instead of a message.
- **Lab results are blocked for named defects.** The review checks status, code, patient reference, a date that is not real, quantity units and social security numbers written with dashes. The limit: it is a small part of the standard, some dashed numbers slip through, and a missing date only warns.

![The lab result review listing what blocks the merge](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vendor-sprint-handoff-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Story table] --> C[Rule checks]
  C --> X[Fix loop]
  C --> M[Message]
  M -->|if configured| G[Model gateway]
  M --> T[Rule template]
  J[Lab result JSON] --> R[Resource review]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, uvicorn |
| Page | One static HTML file |
| Storage | None on the server |
| Model | Optional gateway set by `LLM_GATEWAY_URL` |
| Container | Dockerfile that runs as a non-root user |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
pip install -e ".[dev]"
uvicorn handoff.api:app --port 8080   # http://127.0.0.1:8080
pytest -q
```

Without `LLM_GATEWAY_URL`, rules write the message.

## Technical details

- **Rules.** Patient data stories stay with the internal team, each scheduled story has acceptance criteria, a story starts after what it depends on, and no team goes over capacity. Capacity is 10 points a sprint for the internal team and 13 for the vendor.
- **Brief.** It also names US-based staff, infrastructure as code and an internal reviewer. These are not checked.
- **Fixes.** The app applies one fix at a time and re-checks, up to 40 rounds. It moves stories to the internal team, back to the backlog or to a later sprint.
- **Review input.** Up to 4,000 characters. The date check reads the first ten characters. Oddly shaped fields can cause a server error instead of a finding.
- **Model call.** It sends up to six problem sentences. A visitor id goes with the call. An offline-tier answer is replaced by the rules.
- **Privacy.** The server stores nothing; the plan lives in your browser tab.
- **Not included.** Other FHIR resource types, a terminology server and any tracker connection.
