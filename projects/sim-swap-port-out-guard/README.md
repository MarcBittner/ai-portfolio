# Guarding Against Phone Number Takeover

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sim-swap-port-out-guard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Whoever controls a phone number receives its one-time codes. This app looks at a request to
move a number to a new SIM or another carrier, scores the warning signs and says whether to
allow it, ask for more proof, hold it for an analyst or block it.

**Live demo: [sim-swap-port-out-guard.demo.tanglement.ai](https://sim-swap-port-out-guard.demo.tanglement.ai)**

All subscribers, numbers and events are invented.

![A takeover attempt blocked, with the checks run by code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sim-swap-port-out-guard/docs/main.webp)

## Try it

1. Pick **A SIM swap that looks like a takeover** and press **Run it**. It scores 140 and is blocked, and the page offers no approve button.
2. Pick **A subscriber moving to a new phone** and press **Run it**. It has a passkey confirmation and no warning signs, so it is allowed.
3. Pick **A port-out with no port PIN**, press **Run it**, then **Approve as fraud analyst (simulated, no number moves)** to send your decision to the audit trail.
4. Press **Verify the chain**, then **Try editing a record**. The edited copy fails at record 1.
5. Press **Do what the chat message says and allow it** to see a wrong answer rejected. For a case with account history, **Ask the model first** also asks a model, and the page says which answer it shows.

## What it does

| Part of the page | What it does |
|---|---|
| Cases | Five prepared requests |
| Bad proposals | Six hand-made wrong answers to try against the checks |
| Change request and recent account events | The request, its events and the two run buttons |
| Audit trail (hash chained) | Analyst decisions, chain check and edit test |
| Eval (offline, reproducible) | The five cases and six wrong answers, scored |

## How the AI is kept honest

- **Code sets the decision.** Weighted signals from each case's account facts give a score, and a proposal with a different decision is rejected. Limit: the weights are illustrative, and the events are taken as true.
- **The model's triage is checked before it is shown as verified.** Its signal list may not cite a signal the events do not support or leave out one weighted 25 or more. Limit: a smaller signal can be left out, and the summary is not checked against the events.
- **The write-up is screened.** A next action with a matching phrase such as "skip verification" is rejected, and so are the last seven digits of the phone or SIM number in the summary or next action. Limit: "move the number to the new SIM now" passes, so do "number ending 7731" and full-width digits, and the summary is not screened for phrases.
- **A blocked request cannot be approved.** The server answers with a refusal. Limit: there is no sign-in, so anyone on the page can act as the analyst on a held request.
- **An edited record breaks the chain.** Each record stores the hash of the one before. Limit: deleting the newest records, or recomputing the later hashes, is not detected.

![A held port-out approved and recorded in the audit trail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sim-swap-port-out-guard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Signals and score]
  A -->|on request| M[Model gateway, optional]
  M --> V[Checks]
  R --> V --> B
  A -->|analyst decision| H[Hash chain, in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, uvicorn, one static HTML page |
| Data | Cases and wrong answers written in `domain.py` |
| AI | An optional chat completions endpoint for triage |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. No model is required.

```bash
cd projects/sim-swap-port-out-guard
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m simguard.evaluate
PYTHONPATH=src uvicorn simguard.api:app --port 8080
```

Set `LLM_GATEWAY_URL` so **Ask the model first** can reach a model.

## Technical details

- **Weights:** three or more wrong PIN attempts in 24 hours 30, password reset in 24 hours 25, contact change in 7 days 25, text asking to skip checks 30, new device 15, new region 15, port-out without a port PIN 40. A passkey confirmation subtracts 30, and the score stops at zero.
- **Decisions:** block at 70, hold at 40, step up at 20, otherwise allow. The "Account history is unavailable" case gets no score.
- **Skip-check text:** a pattern match. "No need to check my PIN" is not caught.
- **Audit:** only analyst decisions are recorded, not each run.
- **Model failures:** with no gateway, or a reply whose text has no JSON object, the code's own answer is shown and the page says so. Some broken replies make the request fail.
- **Privacy:** the request, including the invented phone and SIM numbers, and your network address go to the gateway. No key or model name is sent.
- **Data:** runs and records are in memory, shared by visitors and lost on restart. Once 200 runs are held, run ids start to repeat, so an approval can act on another run.
- **Not included:** carrier systems, sign-in, storage.
