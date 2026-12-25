# Booking call review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://booking-call-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A moving company lets an AI voice agent book moves. When a call goes wrong, someone has to
work out why and how to fix it. This app names the failure in a
scripted call, shows the turn that proves it, and runs the matching fix over all the calls.

**Live demo: [booking-call-review-desk.demo.tanglement.ai](https://booking-call-review-desk.demo.tanglement.ai)**

All calls, branches and prices are invented. Shipping is simulated.

![A failed booking call in the review desk](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/booking-call-review-desk/docs/main.webp)

## Try it

1. The first call is open. Its calendar write timed out, yet the agent said the move was booked. Press **Run it**. You see the failure, the turn that proves it and a code fix.
2. Press **Ship the fix to this branch (simulated)**. **Audit** gains a row with the decision and step count.
3. Pick **A price nobody quoted** and press **Run it**. The proving turn is the one where the agent states a dollar amount that no quote returned.
4. Under **Bad proposals**, press **Believes the agent and calls it booked**. It is rejected, with the reason.
5. Pick **Caller hung up at hello** and press **Run it**. The page says "No change proposed".

## What it does

| Part | What it does |
|---|---|
| Cases | Eight scripted calls, each with a branch and transcript; two include tool results |
| Call transcript and tool log | The open call and its two run buttons |
| Bad proposals | Hand-made wrong answers to send through the checks |
| Audit | The latest approve and reject decisions, with the time |
| Eval (offline, reproducible) | Scores the calls and the bad proposals and shows a pass count |

For a failed call the result shows the proposal, each check and a plan: the kind of change (code, config,
workflow or prompt), what the replay caught and which branch gets it first.

## How the AI is kept honest

- **The tool log decides whether a job was booked.** A booked line counts as a failure when no earlier `create_job` result starts with "ok". The limit: the line is found by pattern, such as "you're booked" or "I've booked". "Your move is scheduled" is not caught.
- **A model's proposal is checked against the code's own finding.** The failure, the turn and the fix must match. The limit: the one-line summary is only checked for being short text, so it can say something wrong.
- **A reply with no JSON object falls back to the code's answer.** On a call with something to grade, the same happens when no gateway is set, or the gateway errors or answers from its offline tier. The page says why. The limit: a reply whose content is not text at all makes the run request fail.
- **The replay is not proof that a fix is safe.** A call counts as good when the detectors find nothing in it, and each fix uses one of those detectors. So the replay cannot show a fix blocking a good call.
- **Each branch has its own rule.** A long-distance offer is a failure at the local branch and fine at the other. The limit: it looks for "can", "will" or "happy to" before "out of state", "cross-country" or "to" one of three cities. A refusal with "can't" matches too.

![Checks run by code and the replayed fix for the failed call](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/booking-call-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Detectors and checks in code]
  A -->|optional| G[Model gateway]
  G --> E
  E --> P[Fix plan and replay]
  P --> L[(Audit list in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file |
| Model | Optional, behind a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/booking-call-review-desk
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` before the last line to have
**Ask the model first** call a model. Without it that button shows the code's answer. On the hang-up call no model is asked.

## Technical details

- **Detectors:** five failure types: a booking confirmed before the job was written; a `$` amount no quote lookup had returned; listed words such as "piano", "claim" or "speak to a person", followed by an agent turn with no transfer; a long-distance offer from the local branch; and a request to book with no slot lookup. "450 dollars" is not seen as a price, and cents or a trailing comma can upset the price match.
- **Model:** the request carries no key and no model name, so the gateway must supply both.
- **Privacy:** with a gateway set, the request carries the visitor's address (from `x-forwarded-for` or the connection) in an `x-visitor-id` header.
- **State:** runs and decisions live in memory. Past 200 runs, ids repeat and runs are overwritten, so a decision can land on the wrong run. There is no sign-in, and all visitors see one audit list.
- **Eval:** the calls were written for this app; a pass is not accuracy on real calls.
- **Not included:** audio, a real phone system, a calendar or a real agent.
