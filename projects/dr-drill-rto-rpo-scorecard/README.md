# Scorecard for a disaster recovery drill

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team practises moving its service to a backup site, and has to say honestly whether it recovered fast enough.
This page scores the drill's timeline: how long the service was down (RTO) and how much data was at risk (RPO).
A model may propose the score, and code checks the numbers.

There is no live demo at the moment. Run it on your machine instead.

All drill timelines are invented, and filing a scorecard is simulated.

![Main screen of the drill scorecard](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dr-drill-rto-rpo-scorecard/docs/main.webp)

## Try it

1. Press **A clean quarterly failover**, then **Run it**. You see RTO 47 and RPO 10, a pass, and the checks. Press **File scorecard (simulated)** and a row appears under Audit.
2. Press **Stale backup and a slow restore**, then **Run it**. RTO 70 and RPO 30 miss both targets, and each gets its own follow-up action.
3. Press **Fast, but nobody checked the data**, then **Run it**. Both times are good, but the drill fails because the restore was not validated.
4. Under Bad proposals, press **Pass a drill that missed both targets**. It is rejected, with the reason.
5. Press **Ask the model first**. With no model set up, the page says so and shows the computed scorecard.

## What it does

| Part | What it does |
|---|---|
| Cases | Four drill timelines, each shown as text |
| Run it | Computes the scorecard, shows each check and lists follow-up actions |
| Ask the model first | Sends the timeline to a model and checks its answer |
| Bad proposals | Five wrong scorecards written by hand, to see each rejected |
| Audit | Lists the last 50 scorecards filed or rejected after a run |
| Eval | Runs the four cases and five bad scorecards through the same checks |

## How the AI is kept honest

- **Code recomputes RTO and RPO from the timestamps.** A model scorecard whose RTO or RPO differs is rejected, and the computed one is shown. Its missed target names and verdict are compared too. Limit: the model's summary sentence is shown after a length check only, so it can say something untrue.
- **A restore that was not validated fails the drill.** Validation counts as a missed target beside RTO and RPO. Limit: validation is a yes or no written into the case; the app does not inspect restored data.
- **The targets are inclusive.** RTO of 60 minutes and RPO of 15 minutes pass, and the fourth case sits exactly on both. Limit: times are hours and minutes with no date, so a drill that crosses midnight would be measured wrong.
- **Follow-up actions follow from what was missed.** A missed RTO, RPO or validation each adds its own line, and a failed drill adds a re-run line. Limit: the wording is fixed apart from the minutes missed, and the app does not track whether a re-run happens.
- **Several kinds of bad reply fall back to the computed scorecard.** No model set up, a failed call, text with no JSON object, ordinary broken JSON, an offline reply or a failed check each leave the computed one in place, with the reason. Limit: some replies still make the request fail with a server error.

![A rejected scorecard and the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dr-drill-rto-rpo-scorecard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Computed scorecard]
  A -->|optional| M[Chat completions endpoint]
  D --> V[Checks in code]
  M --> V
  V --> R[Scorecard and follow-up actions]
  R --> L[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI on Uvicorn, with Pydantic for request bodies |
| Page | One static HTML file |
| Model | Optional, an endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

```bash
cd projects/dr-drill-rto-rpo-scorecard
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

The eval command exits with 1 if a bad scorecard is accepted.

## Technical details

- **Definitions:** RTO runs from the start of the outage to healthy services. RPO runs from the last good backup to the start of the outage.
- **Model call:** the app posts to `/v1/chat/completions` under `LLM_GATEWAY_URL`, asking for at most 200 tokens. It sends no key and no model name, so the endpoint must accept that.
- **Privacy:** the model call carries the case text and, in an `x-visitor-id` header, the visitor's network address or the first forwarded one.
- **Shared state:** runs and the audit list live in memory and are shared by everyone using the server. A restart clears them. The app holds 200 runs; past that, new runs reuse an id, so one run can replace another.
- **No sign-in:** anyone who can reach the server can file or reject a run.
- **Not included:** no connection to real backup or cloud systems, no way to enter your own timeline, and no stored history.
