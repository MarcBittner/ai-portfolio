# Screening Call Scorecard Auditor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://screening-call-scorecard-auditor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A staffing agency's phone agent has screened a candidate. Before the result reaches a
recruiter, this app turns the call transcript into a scorecard and checks it against what
the candidate said and against questions the agent should not have asked.

**Live demo: [screening-call-scorecard-auditor.demo.tanglement.ai](https://screening-call-scorecard-auditor.demo.tanglement.ai)**

All calls, candidates and clients are invented. Sending to a recruiter is simulated.

![A scorecard with the checks run by code and the hand-off steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/screening-call-scorecard-auditor/docs/main.webp)

## Try it

1. Press **Candidate meets every must-have**, then **Run it**. The checks pass, the score is 3 of 3 and the advice is to advance.
2. Press **Send to recruiter (simulated)**. The **Audit** panel lists the approval.
3. Press **The agent asked an illegal question** and run it. The age question in turn t3 puts the call in review and the hand-off goes to compliance first.
4. Press **Allowed for one client, banned for another** and run it. This client bans questions about past pay, so turn t3 is flagged.
5. Under **Bad proposals**, press **Cites the agent's own question as evidence**. It is rejected, with the reason.

## What it does

| Part of the page | What it does |
|---|---|
| Cases | Six invented calls for two clients |
| Run it | Scores a call with keyword rules and shows the checks; a call with nothing to score gets none |
| Ask the model first | For a call with something to score, asks a model for the scorecard and checks it the same way |
| Bad proposals | Six hand-made wrong scorecards to try against the checks |
| Audit | The latest approvals and rejections |
| Eval (offline, reproducible) | The rules run on the cases and the bad proposals |

## How the AI is kept honest

- **Code compares a model scorecard with its own answer before calling it verified.** The comparison is loose in places: a missing failed list passes when nothing failed. The code reads with keyword patterns, so "I am not forklift certified" reads as certified.
- **Evidence has to be the candidate's turns.** A proposal that cites an agent turn is rejected. The cited turns are the first candidate turn that answers each criterion, so a later correction is not seen.
- **A banned question sends the call to review.** Patterns cover age, family and origin, plus past pay for one client. A rewording such as "When were you born?" passes.
- **A must-have the patterns cannot read is neither met nor failed.** A call with other answers then goes to review. Some dodges slip through: "Can I get back to you about nights?" reads as yes.
- **The model's summary sentence is barely checked.** Code asks for a short text and does not read it. A model reply with the wrong value types can also fail the run with an error instead of falling back.

![A wrong scorecard rejected with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/screening-call-scorecard-auditor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Call transcript and client rubric] --> D[Keyword rules derive the answer]
  T -->|on request| M[Model gateway]
  M --> V[Compare with the derived answer]
  D --> V
  V --> S[Scorecard and hand-off steps]
  S --> P[Person approves or rejects]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| API | FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | A gateway set with `LLM_GATEWAY_URL`; rules only without it |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/screening-call-scorecard-auditor
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate     # exits 1 if the gate fails
uvicorn gate.api:app --port 8080
```

## Technical details

- **Rules:** for a call with something to score, a compliance flag or an unanswered criterion means review. Otherwise a failure means decline, and no failure means advance.
- **A call with no answers and no banned question** gets no proposal, so there is nothing to approve.
- **Main API routes:** `POST /api/run`, `POST /api/decide`, `GET /api/audit` and `GET /health`.
- **State:** runs and the audit list are kept in memory and shared by all visitors.
- **Eval:** the cases were written for this repository, so the gate tests the rules and not accuracy on real calls.
- **Not included:** audio, speech recognition, a real phone system or a database.
