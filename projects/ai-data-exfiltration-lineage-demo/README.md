# Data Exfiltration Lineage Demo

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-data-exfiltration-lineage-demo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security teams want to stop confidential data from being pasted into outside AI tools. Tools
that only scan the text miss a customer list that was retyped as a summary. This app decides
from where the data came from, and shows what a content-only check would have done.

**Live demo: [ai-data-exfiltration-lineage-demo.demo.tanglement.ai](https://ai-data-exfiltration-lineage-demo.demo.tanglement.ai)**

All data is invented: 18 cases, the people and devices in them, and test card numbers. No real computer is monitored.

![The Walkthrough tab with a retyped customer list blocked by its origin](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-data-exfiltration-lineage-demo/docs/main.webp)

## Try it

1. The page opens on **Walkthrough**, with **Same customer list, retyped as a summary**. The lineage decision is "Block". The **Content-only control** allows it, because no name or number pattern is left.
2. Choose **Press release text after the approved publish step**. Now the lineage decision allows the text, and the content-only check blocks it.
3. Choose **Roadmap pasted by someone who gave notice last week**. The risk signal raises a warning to a block. Switch to **Monitor first (typical POC start)**: the page then says what it would have blocked.
4. Open **Try your own**, pick a source, the steps on the way and a destination, and press **Evaluate**.
5. Open **Scorecard** to compare both methods on the same labelled cases.

## Screens

| Screen | What it does |
|---|---|
| Walkthrough | Plays a prepared case step by step, with both decisions |
| Try your own | Builds a case from your choices and evaluates it |
| Scorecard | Counts caught, missed and falsely blocked cases for both methods |
| Policy | Shows the decision table for labels and destinations |

## How the AI is kept honest

- **Code decides; the model only words the explanation.** The decision is made from the policy table before a model is asked. With no model, a fixed template explains it. Limit: a wrong label or a wrong table entry still gives a wrong decision.
- **An explanation without the right decision word is replaced.** A test reply saying "Allowed, no problem." for a blocked case was rejected, and the template appeared with the reason. Limit: only decision words are checked. Replies with an invented customer count, or saying "This was not blocked.", got through.
- **Labels follow the data through copies and rewrites.** The customer list keeps its label through four steps. An unapproved redaction does not remove it; an approved one does. Limit: when the trail is lost, so is the label. A screen that was photographed and retyped is allowed.
- **Approved publishing clears the labels.** That is why the press release passes. Limit: the clearance is total. After an approved publish step, a pasted access key was allowed too.
- **The scorecard shows the misses.** On 16 cases in scope, lineage gets 15 exactly right and misses one risky case. The content-only check gets 4. Limit: the cases were written for this demo, so the gap between the methods is not a field result.

![The Scorecard with both methods side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-data-exfiltration-lineage-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  F[Invented cases] --> A
  A --> L[Lineage: labels carried step by step]
  L --> P[Policy table and risk signal]
  A --> C[Content-only patterns]
  P --> D[Decision]
  D --> T[Template explanation]
  D -.->|optional| M[Model gateway]
  M --> W[Decision word check]
  W -->|rejected| T
  T --> B
  W --> B
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with its own script, no framework |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Data | Python data in `data.py`; no database |
| Model | Optional; the server calls a chat gateway at `LLM_GATEWAY_URL` |
| Tests | pytest, and Ruff for linting |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/ai-data-exfiltration-lineage-demo
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 -m pytest -q
uvicorn exfil_lineage.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in. The model gets the case title, the user's role, labels, destination and reason, not the pasted text. The visitor's network address goes along in a request header.
- **Labels:** each source has starting labels with a severity. Copy, rewrite and export steps keep them; approved redact and publish steps remove them. See `src/exfil_lineage/`.
- **Policy:** outside destinations block high and critical data and warn on medium. The approved AI tool allows everything except secrets, which bring a warning.
- **Scope:** personal devices outside the pilot group are reported as out of scope, not as safe. A source with no trail is allowed with a note calling it a known gap.
- **Model:** a reply is capped at 110 tokens, with one retry when the gateway is busy.
- **Tests:** `tests/` covers labels, decisions, the scorecard, the text check and the API.
- **Not included:** an agent on real computers, browser or file system hooks, sign-in, and storage of past decisions.
