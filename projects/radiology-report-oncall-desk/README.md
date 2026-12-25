# Radiology report on-call desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://radiology-report-oncall-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A radiologist is waiting for an AI-written impression and it has not arrived. This desk lays
out the evidence for the on-call engineer, who can approve a fix and draft a review that blames
no one.

**Live demo: [radiology-report-oncall-desk.demo.tanglement.ai](https://radiology-report-oncall-desk.demo.tanglement.ai)**

All patients, hospitals, incidents and timings are invented.

![An incident with its trace, cause and proposed fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/radiology-report-oncall-desk/docs/main.webp)

## Try it

1. The page opens on INC-1, where impressions are minutes late. The trace shows the time going into the study queue, not the model. The cause card says GPU capacity was lost.
2. Press **Approve and run (simulated)** with the name box empty: it is refused. Type a short name and press it again. The command is shown as simulated.
3. Under **Blameless review**, press **Try a bad draft**. All five rules fail. Then press **Ask the model to draft it**. The draft it returns is checked by the same rules.
4. Press the button for **A short latency blip**. No explanation passes all its checks, so the desk says it cannot tell and offers no approval.
5. Scroll to **Alert strategy: who gets woken, and why**. Paging on causes pages 19 times, 17 of them falsely, and misses one incident of three. Paging on late reports pages 3 times and catches all three.

## What it does

| Part | What it does |
|---|---|
| The page | Five invented incidents, each with its alert text, team and delayed studies |
| Where the time went | One study's time at each of five hops against normal |
| Timeline | Numbered events that a review can cite |
| Blameless review | Edit a draft, ask a model for one, and see which rules it passes |
| Alert strategy: who gets woken, and why | One day replayed under two ways of paging |
| Eval | 11 labelled cases for the causes and the review rules |

## How the AI is kept honest

- **The model writes only the review.** The cause card and the fix come from rules: a cause is named when exactly one of four explanations passes all its checks. No rule compares a draft's "Why" line with that cause, so a draft blaming the wrong part can still pass.
- **A draft gets five checks.** They cover identifiers, blame, cited events, figures and an owning team. "Priya messed this up" passes, and so does a cost written in words.
- **The model is given incident facts, not the HL7 message.** The page also shows that message with the patient id, name, birth date and one order field removed. It clears only those fields, so other identifiers stay.
- **Approval asks for a name.** An empty box is refused. There is no sign-in, and no command is run.
- **Paging on late reports is compared on one day.** On that invented day it catches three of three incidents with no false page. Averaged over the incidents each way caught, it takes 6 minutes to page against 4.

![A blaming draft failing the review rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/radiology-report-oncall-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  I[Hand-written incidents] --> D[Cause checks]
  A --> D
  A --> R[Review rules]
  A -->|on request| W[Review draft]
  W -.->|optional| M[Chat completions endpoint]
  W --> R
  A --> P[Alert day replay]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Uvicorn and Pydantic |
| Page | One static HTML file with inline script |
| Data | Python constants, no database |
| AI | Optional chat completions endpoint for the review draft |
| Tests | pytest and a labelled eval |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/radiology-report-oncall-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m radoncall.evaluate    # non-zero exit if a case fails
uvicorn radoncall.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser. To have a model draft reviews, set `LLM_GATEWAY_URL` to the base address, without /v1, of an OpenAI-style chat completions service that needs no key and no model name.

## Technical details

- **Nothing is filed or run:** the page says whether a review is ready to file, and an approval only prints the simulated command.
- **Fallback:** with no endpoint set, or when the call fails with an HTTP error or times out, the built-in template is shown and labelled.
- **Privacy:** a configured endpoint receives the writing instructions, the incident facts and a visitor id.
- **Data:** incidents, traces and the replayed day are constants in the code.
- **Tests:** they cover the diagnosis of all five incidents, approval, the template review, the bad draft, redaction and the alert comparison.
- **Limits:** this is not a de-identification system. The Prometheus rules on the page are samples, and their long-window thresholds differ from the ones the replay uses.
