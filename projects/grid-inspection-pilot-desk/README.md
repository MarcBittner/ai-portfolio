# Grid inspection pilot desk

[![Live demo: not running](https://img.shields.io/badge/live_demo-not_running-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/grid-inspection-pilot-desk#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team selling photo inspection of power lines has to tell a utility what a trial will cost,
whether the findings are good enough, and what happens to its data. This app walks through
that trial: it sizes the work, scores sample findings, sends ticked repair orders to a stand-in
system and answers security questions from a fixed table.

**Live demo: [not running, run it from the code](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/grid-inspection-pilot-desk#run-it)**

The utilities, assets and labels are invented. No photo is analysed: the findings are generated.

![Effort and timeline for a distribution utility](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grid-inspection-pilot-desk/docs/main.webp)

## Try it

Start the app as shown under Run it, then open http://127.0.0.1:8033.

1. Press **Size the pilot**, then **Write the call note**. You see days of work, weeks, reviewer hours and a short note.
2. Under **Customer**, pick the distribution utility and press **Size the pilot** again. The effort grows and thermal imagery is out of reach.
3. Open **2 Pilot validation** and press **Run the pilot on this sample**. Read the asset id matches before and after the fixes, then precision and recall per class.
4. Open **3 Work orders** and press **Propose work orders**. Tick the first two, tick **make the first send fail (503)** and **send twice**, and press **Send approved**. You see a retry, then duplicates suppressed.
5. Open **4 Security review**. Click the question about a work order made twice, then **What does the contract cost?**, which is declined.

## Screens

| Screen | What it does |
|---|---|
| Scope | Days per work item, calendar weeks, reviewer hours, what is out of reach |
| Pilot validation | Data problems in the export, a threshold sweep, a verdict per class and a map |
| Work orders | One proposed order per asset, showing up to 12, with delivery results |
| Security review | Answers with the fact ids they rest on, or a refusal to guess |
| Eval | Scores for retrieval, data checks, delivery checks and the chosen threshold |

## How the AI is kept honest

- **The model only writes two kinds of text.** It drafts the call note and rewords a security answer. Sizing, scores and order delivery are plain code. The limit: the findings being scored come from a random generator, not a vision model.
- **A draft is checked before it is shown.** It must cite an id it was given, such as [F4]. An unknown id in that form, or an unlisted number such as 7, gets it rejected, though 2 and 3 pass. The limit: other ways of writing ids and numbers pass, and meaning is not checked.
- **A question that matches the table too weakly is declined with no model call.** Matching compares shortened words, weighted by rarity. The limit: an unrelated question with the right words is still answered, such as one about promising delivery in two weeks.
- **An order without a tick is not sent.** The server rebuilds the first 12 orders and sends those whose ids arrive as ticked. The limit: changing the threshold after proposing can drop ticked orders, and there is no sign-in.

![Data problems and per class results on the distribution sample](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grid-inspection-pilot-desk/docs/after.webp)

To use a model, set `LLM_GATEWAY_URL` to a gateway. If it refuses the connection or returns an error status, the plain text is shown and labelled.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Sizing tables]
  A --> V[Data checks and scoring]
  V --> D[Generated sample]
  A --> W[Work orders and stand-in receiver]
  A --> F[Fact table]
  A -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional chat completions gateway, called with urllib |
| Tests | pytest, with the FastAPI test client |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and bash. Run these from the repository root.

```bash
cd projects/grid-inspection-pilot-desk
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

The eval command rewrites eval-report.md.

## Technical details

- **Samples:** two seeded sets of 240 images each, with invented asset registers. The distribution one has messy ids, GPS outliers and repeated rows.
- **Sizing:** the days and seconds per image are this demo's assumptions, not measurements.
- **Delivery:** orders are signed with HMAC-SHA256 and tried up to 3 times. The receiver is rebuilt on each press, so duplicates are caught only within one press.
- **Privacy:** with a gateway set, a call note sends its facts, and an answered question sends the question and matched facts. Both send a visitor id taken from the request.
- **Evaluation:** 28 questions and 64 delivery checks. The questions and facts were written together, so the scores show consistency only.
- **Not included:** the security facts describe a planned deployment. This demo has no sign-in and writes no audit log.
