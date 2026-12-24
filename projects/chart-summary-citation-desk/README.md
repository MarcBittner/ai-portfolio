# Chart summary with citations

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://chart-summary-citation-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A doctor has a few minutes to read a patient's chart before a visit. This app writes a short
summary where each line points to the chart line it came from, and strikes out statements its
checks find unsupported.

**Live demo: [chart-summary-citation-desk.demo.tanglement.ai](https://chart-summary-citation-desk.demo.tanglement.ai)**

All patients are invented. Nothing here is medical advice.

![The summary of one patient beside the chart it cites](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/chart-summary-citation-desk/docs/main.webp)

## Try it

1. Press a blue line tag beside a statement in the summary. The chart line behind it lights up.
2. Under **Try to slip one past the check**, press **Check**. The sample sentence about lisinopril is held back, because the chart shows the drug was stopped.
3. In the **Summarizer** list pick **v1: lists every mention**. A stopped drug, a relative's illness and a denied condition appear struck through, each with a reason.
4. Press **Draft with AI**. A model drafts its own summary, up to 8 lines of it go through the same check, and the page names what answered.
5. Press **Helen O.**, then **Wrong** beside Atorvastatin. The score table at the bottom now counts it as a wrong fact. **Clear corrections** undoes it.

## What it does

| Part | What it does |
|---|---|
| Patient buttons | Switch between three invented patients |
| Before the visit | Problems, current medications, allergies, latest results and open follow-ups, each with a line tag. Empty sections are left out |
| Chart | The dated lines the summary is built from |
| AI draft | A model's sentences, checked by code, held ones struck through |
| Can v2 replace v1? | Scores both rule summarizers against hand-labelled facts and says whether to ship the newer one |

## How the AI is kept honest

- **The model only drafts a second opinion.** Rules write the summary at the top. The draft sits in its own card and does not change it. A held line among the 8 it can keep is shown there, struck through with the reason.
- **A recorded stop can hold a medication back.** It works when the last cited line or a later one says a listed drug was stopped or discontinued, with no later restart. A draft line that also mentions an allergy skips this. One chart says a patient "quit taking" a drug, and the rules miss it.
- **A relative's illness or a denial can be caught.** For a listed condition, the check compares the cited lines for words such as mother or father, or "denies" and "no history of". A sentence with its own family word skips the relative test, one with a denial phrase skips the denial test, and an aunt on the chart line is not covered.
- **A doctor's correction joins the score.** **Wrong** adds the fact to what both summarizers must not state; a fact already on that list is not counted twice. It does not edit the summary, and it lasts until cleared or the server restarts.

![A stopped drug and a relative's illness struck out, with the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/chart-summary-citation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rule summarizer]
  A --> D[Model draft] --> G[Model gateway]
  R --> V[Claim check]
  D --> V
  H[Hand labels and corrections] --> E[Release gate]
  R --> E
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| API | FastAPI with Pydantic, served by Uvicorn |
| Page | One static HTML file with its own script |
| AI | Optional, over a chat completions gateway |
| Data | Charts and labels in the code, corrections in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn chartdesk.api:app --app-dir src --port 8080
```

Open http://localhost:8080. To enable the AI draft, set `LLM_GATEWAY_URL` to a chat completions gateway that needs no key and no model name. Without it, the draft card says the model was not used.

## Technical details

- **Privacy:** there is no login. A draft request sends the invented chart to the gateway, with an id taken from the request's forwarded header or network address.
- **Shared state:** visitors share one list of corrections.
- **Summarizers:** `v1` lists drugs and conditions without reading stops, family history or negation. `v2` reads them, lists a drug only from a line that starts, continues, increases or refills it, and drops completed follow-ups.
- **Release gate:** `v2` is marked to ship when it states no more wrong facts than `v1`, finds no fewer required facts and misses no allergy. It switches nothing.
- **Tests:** no test calls a model.
