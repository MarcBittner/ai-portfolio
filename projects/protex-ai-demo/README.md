# Fleet health and staged release console

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

A team ships new software to camera computers at many work sites. A bad release should
stop early. This console rolls a release out in three rings, halts and rolls back when
errors climb, and checks that video clips from European sites are stored in Europe.

There is no hosted demo; run it on your own machine. All sites, figures and clips are invented.

![The release console after a release was halted and rolled back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/protex-ai-demo/docs/main.webp)

## Try it

1. Open the **1 Fleet health** tab and press the row for US-E-04. Four 7-day charts appear for that site.
2. Open **2 Staged rollout** and press **Start rollout** with v2.14 chosen. The first ring passes. The second halts, five sites go back to v2.13, and the evidence shows burn rate, error budget and two traces.
3. Press **Write incident summary**. A short summary appears, labelled with who wrote it.
4. Choose v2.15 under **Release** and press **Start rollout**. It reaches all 24 sites.
5. Open **3 Residency and cost** and press **Place an EU clip in a US bucket**. The tile turns red and the clip is named. **Reset this session** turns it green again.

## Screens

| Screen | What it does |
|---|---|
| Fleet health | A tile per region, a table of 24 sites, and 7-day charts for one site |
| Staged rollout | Release choice, ring results, timeline, evidence, summary and the pipeline files |
| Residency and cost | Clip counts per bucket, rule violations, and daily cost per region |

## How the AI is kept honest

A model is used in one place: the words of the incident summary.

- **The halt is decided by code.** A function compares the ring's bad-event ratio with a 1% budget and decides whether to halt. The limit: it judges the ring as a whole, so a small group's fault can hide in a large healthy ring, and it does not read latency.
- **The summary comes after the decision.** It is built from the finished result and does not feed back into the gate. The limit: a model's text is trimmed and shortened if long, but its figures are not checked.
- **It still works without a model.** With no gateway set, or no usable reply, a template writes the summary and the page says so. The limit: the template knows only this one kind of incident.
- **The residency check reads where each EU clip is recorded.** It names a clip whose bucket is outside the EU. The limit: it reports a misplaced clip and does not block the move.

![A misplaced EU clip turns the residency tile red](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/protex-ai-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> D[Seeded fleet telemetry]
  A --> R[Rollout and burn-rate gate]
  R --> S[Summary writer]
  S -.->|optional| M[LLM gateway]
  A --> C[Residency check and cost flag]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Screen | One HTML page with its own script and styles |
| Model | Optional, a gateway that answers at `/v1/chat/completions` with no model name or key sent |
| Shown for review | Terraform and a GitHub Actions release workflow |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/protex-ai-demo
pip install -e ".[dev]"
uvicorn protex_fleet.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to the base address of such a gateway to have a model write the summary.

## Technical details

- **Data:** hourly figures for 7 days, built from a fixed seed. Three faults are planted: stream drops at one site, a disk filling at another, and a bad build on one device type.
- **Rollout:** rings of 2, 5 and 24 sites, each watched for 6 simulated hours. The whole run is computed at once; the page then reveals it step by step.
- **Cost:** a day is flagged above 1.5x the region's median. The one flagged day is planted, and the note linking it to the disk fault is fixed text.
- **State:** rollout results and clip places are kept in memory under a new random id for each page load.
- **Tests:** run `pytest`. One test still expects text from the earlier README and fails.
- **Pipeline files:** the Terraform and workflow in `src/protex_fleet/files` are shown on the page and never applied.
- **Not included:** real devices, cameras, cloud resources, a database and sign-in.
