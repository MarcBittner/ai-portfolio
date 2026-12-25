# Engineering org handoff readiness

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://eng-org-handoff-readiness.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A new technical leader takes over a team that handles medical records and needs to know what is
fragile. This board lists who holds the keys, which runbooks were tested, which releases have a gate,
and whether interviewers agree.

**Live demo: [eng-org-handoff-readiness.demo.tanglement.ai](https://eng-org-handoff-readiness.demo.tanglement.ai)**

The platform, its people and all its data are invented.

![Readiness board with milestones and open findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eng-org-handoff-readiness/docs/main.webp)

## Try it

1. The **Readiness** screen opens first, with 0 of 7 milestones met. Press **Mark fixed** on the S02 document-store credential finding. The credential milestone moves from 4 to 5 of 12.
2. In the system map, press **Draft next step** on S08. You see its findings and, with a model server, a sentence marked accepted or rejected.
3. Open **Release gates**. Summarizer v15 is blocked: dosage 7 of 10 against a minimum of 90%, and one leaked identifier. A settlement load is blocked: 33 rows are missing.
4. Open **Hiring loop** and press **Draft debrief** for Candidate 1. Raw votes say hire (2 of 3); calibrated votes say no hire (1 of 3).
5. Open **Decision record** and press **Draft limitations**. Then open **Check the checks** to see the labelled cases.

## Screens

| Screen | What it shows |
|---|---|
| Readiness | Milestones for days 30, 60 and 90, findings, and a system map |
| Release gates | Two summarizer releases by test class, and two data loads |
| Hiring loop | Interviewer offsets, raw and calibrated votes, and a debrief draft |
| Decision record | The facts for one pending decision, and a limitations draft |
| Check the checks | Labelled rule cases and scripted model replies against the draft checks |

## How the AI is kept honest

- **Code computes findings and verdicts.** Milestones, gates and votes are plain functions. The model only words draft text.
- **A next step is screened.** Reasons to reject include digits not found in the prompt, a listed word such as "waive" or "fully", a square bracket, and not opening with the letters of the owning team's name (Platform when there is no owner). Digits match as text, so on S08 a 9 passes because the prompt holds 90. A weakening in other words also passes.
- **A limitations draft must cite both blockers.** It needs the unsigned agreement and the measured leak by fact id, and no unknown id in square brackets. A sentence saying the agreement is signed passes.
- **A debrief is checked against the vote.** It must contain the first word of the weakest dimension, even inside a longer word. A phrase test looks for the opposite verdict. "Recommend hiring" slips past on a no-hire candidate.

![Release gates blocking the newer summarizer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eng-org-handoff-readiness/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Invented data] --> E[Rules and gates]
  A --> E
  A --> J[Draft jobs in memory]
  J -->|facts| M[Model server, optional]
  M -->|draft| C[Draft checks]
  C --> J
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One static HTML page |
| State | Fixes in the open page, drafts in server memory |
| AI | An optional model server, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/eng-org-handoff-readiness
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn eoh.api:app --port 8080
```

For model text, set `LLM_GATEWAY_URL` to the base address of a server that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Privacy:** the data is invented. With a model set, it receives the facts for a draft and a caller address, which a request header can override. The server keeps recent draft jobs in memory, and a job id reads one.
- **Data:** 12 systems, 7 of them holding medical records.
- **Gates:** the release gate reads pass or fail marks written into the code for 36 cases; no summarizer runs. A verdict is shown and stops no deploy. The load check compares row counts and summed totals, so errors that cancel pass.
- **Calibration:** each interviewer's average minus the panel's is removed, a vote is an adjusted average, rounded to two decimals, of 3.0 or more, and two votes of three hire.
- **Fixes:** eight findings have a **Mark fixed** button. A reload clears them.
- **Model failures:** with no server, a failed call or the server's offline tier, no draft is accepted.
- **Tests:** 19 tests cover the rules, gates, calibration, draft checks and the API with a stubbed model. The labelled cases were written by the author.
- **Not included:** connections to real systems, sign-in, storage.
