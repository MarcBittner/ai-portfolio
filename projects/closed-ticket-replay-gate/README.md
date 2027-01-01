# Closed-ticket replay: which support replies may go out without a person?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://closed-ticket-replay-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)

A support automation can look right on most tickets and still send the wrong answer to one whole group of customers.
This tool replays the automation on tickets that agents already closed, finds the exceptions it missed, and decides
for each step who presses send.

**Live demo: [closed-ticket-replay-gate-demo.tanglement.dev](https://closed-ticket-replay-gate-demo.tanglement.dev)**

The tickets, customers and products are invented.

![The process map with checked tickets, wrong replies and a decision for each step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/closed-ticket-replay-gate/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The map agrees with the agents on 83% of the checked tickets, yet only one of four steps may send alone.
2. Press **Find what the map missed**. The first finding: a password reset is wrong for people who sign in through their institution.
3. Press **Add this exception** for **Send institution login guide**, then again for **Move account to new email**. "Send password reset" now reads **Sends alone**.
4. Press **Go to the first two weeks live**, then **Run the first two weeks**. A product changes its sign-in on day 3. The step stops that evening, after 6 wrong replies instead of 41.
5. Press **Add these weeks to the closed tickets**. The replay takes the step back and offers the new exception, **Reset two-step sign-in**.

## Screens

| Screen | What it does |
|---|---|
| Replay | Shows each step with its checked tickets, its worst case and who sends. Steps, exceptions and limits can be edited |
| First two weeks live | Runs ten working days after the release and stops a step that goes bad |
| Try one ticket | Masks one message, shows the step it takes and the reply |
| Process sheet | Writes goal, steps, exceptions and decisions as a document to download |
| Use my own tickets | Reads a CSV of closed tickets, also with a bot's recorded answers in `bot_answer` |

## How the AI is kept honest

- **A good average does not release a step.** Each step needs its own proof: the highest error rate its checked tickets still allow, at 95% confidence, must be within the limit for that kind of answer. The limit: the agent's last answer counts as right, so a habit of wrong answers passes.
- **Exceptions must hold on tickets the search did not see.** Three of every five tickets are searched and two are kept back. The limit: the same kept-back tickets serve each new search, so many rounds weaken the proof.
- **Recent failures outweigh old successes.** A step stops at odds of 20 to 1 that it is four times worse than its limit, and a bad last fortnight blocks a release. The limit: the run assumes that outcomes are known the same evening.
- **A model words the reply, code checks it.** The model gets the approved text and the masked ticket. A draft with another link, a new number, a promise or a claim that something was done is replaced by the approved text, and the screen says which one you see. The limit: the checks read words, not meaning.

![Two weeks after the release: a step is stopped after day 3](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/closed-ticket-replay-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: map and own file] --> A[FastAPI]
  A --> R[replay.py: who sends]
  A --> M[missed.py: exceptions]
  A --> L[live.py: stop rule]
  R --> S[stats.py: exact tests]
  M --> S
  A --> D[draft.py: wording and checks]
  D -. optional .-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | JavaScript, HTML and CSS without a build step |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| AI | Optional gateway in `LLM_GATEWAY_URL` with a `/v1/chat/completions` address |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/closed-ticket-replay-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn replaygate.main:app --port 8080
```

Then open http://localhost:8080. For a model, set `LLM_GATEWAY_URL`, and `LLM_GATEWAY_KEY` or `LLM_MODEL` if yours needs them.

## Technical details

- **Privacy:** the server stores no ticket. The map and a visitor's file stay in the browser tab and travel with each request.
- **Masking:** patterns find email addresses, phone numbers, researcher IDs and links. Names are found in greetings, sign-offs and the `name` column, so a name in mid-sentence can slip through.
- **Sensitive tickets:** in "Try one ticket", words such as "patient" or "passport" send the message to a person and keep it from the model. The replay does not apply this word list.
- **Limits:** 5,000 rows, 30 columns and 3 MB a request.
- **Tests:** the statistics are checked against cases worked out by hand and a published sampling table.
- **Assumptions:** monthly figures are checked error rates times ticket volume. Without `minutes`, 10 per ticket are assumed.
- **Left out:** sign-in, a help desk connection and real sending. The release decision comes first.
- **Main choice:** plain conditions instead of a trained classifier, so a support lead can read each rule.
- **At ten times the size:** keep tickets in a database, search each night, and sample fresh tickets for the check.
- **Legal duties:** real tickets are personal data. They need a legal basis, a deletion date and a contract with the model provider.
