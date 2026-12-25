# Claim Origination and Matching Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claim-origination-matching-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A firm that files consumer claims has to pick which data breaches and privacy cases are worth
pursuing, and who is owed money. This app scores incident notices for a person to approve and
matches people to open claims from the sources they permit.

**Live demo: [claim-origination-matching-desk.demo.tanglement.ai](https://claim-origination-matching-desk.demo.tanglement.ai)**

The notices, companies, people, amounts and law summaries are invented or simplified.

![A referred case with its score, authorities and memo](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-origination-matching-desk/docs/main.webp)

## Try it

1. On **1 Origination**, leave **Notice** at N-01 and press **Run**. The verdict is refer, with a score of 7, the authorities and a memo. Press **Approve and open case**.
2. Press **1 Origination** again and run N-02, then N-05. One is declined and one needs more facts, with no model call.
3. Press **3 Matching**, leave **Person** at P-1 and press **Run match**. Three claims are eligible and one is locked.
4. Untick **Travel receipts** and press **Run match** again. The airline claim turns locked and the travel data is not read.
5. Press **4 Evaluation and cost** for the scores, a keyword baseline, the one miss and the cost estimate.

## Screens

| Screen | What it does |
|---|---|
| 1 Origination | Reads a sample notice and shows the extracted facts, verdict and memo |
| 2 Review queue | Cases, approve or reject, and recent audit entries |
| 3 Matching | Checks listed claims against a person's permitted sources |
| 4 Evaluation and cost | Labelled results, matching checks, cost estimate and gate |

## How the AI is kept honest

- **Code gives the verdict and the payouts.** Keyword extraction and fixed rules decide them; no model does. The extraction is narrow: a count written in words is missed.
- **The memo gets a few checks.** Some unknown authority tags and unknown figures bring the template. The checks are pattern matching, so wrong statements can pass.
- **The match summary gets a lighter check.** It is pattern matching too, and can still pin a figure on the wrong claim.
- **Consent is checked where data is read.** A source that was not granted is refused and its claims show as locked. The browser states what is granted, and there is no sign-in.
- **A referred case waits for a decision.** Only a pending case can be approved or rejected. Any visitor can press the button.

![The matching screen with one source not permitted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-origination-matching-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> O[Extract and score]
  O --> Q[Review queue]
  A --> M[Consent-gated matching]
  A --> N[Model text, then checks]
  N --> G[LLM gateway, optional]
  Q --> L[(Audit log in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, uvicorn, Pydantic |
| State | In memory, no database |
| AI | Optional chat completions gateway, set with `LLM_GATEWAY_URL` |
| Screen | One static HTML page with inline script |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. No keys. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn claimdesk.api:app --port 8000
```

Then open http://localhost:8000. `python3 -m claimdesk.evaluate` prints the scores.

## Technical details

- **Referral:** a score of 3 or more refers a case. The settlement estimate for breach and privacy cases assumes 5% of exposure.
- **Evaluation:** 17 labelled notices and 20 person and claim pairs, written alongside the rules. It is a coarse gate, not an accuracy figure.
- **Privacy:** the gateway gets computed facts, not the notice text, plus the match results and your address. Visitors share the case list and audit log.
- **Gateway:** no key is sent. With a well-formed address, an unreachable gateway gives the template; an unexpected reply can fail the request.
- **Tool list:** `/tools` describes four operations as schemas. It is not an agent or an MCP server.
- **Not included:** real legal advice, real accounts or data sources, sign-in or storage.
