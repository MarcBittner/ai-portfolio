# Design, Diff and Incident Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://design-diff-incident-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A lead engineer reviews a design before it is built, reviews the code, and finds the cause
when the live service fails. This app shows those three jobs on sample cases from a small
payments-style service, and writes down the findings at each step.

**Live demo: [design-diff-incident-desk-demo.tanglement.ai](https://design-diff-incident-desk-demo.tanglement.ai)**

The designs, code changes and logs are all invented.

![A design held for unsafe retries, with the question for its author under each finding](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-diff-incident-desk/docs/main.webp)

## Try it

1. Under **1. Design review**, press **Quote service: fast to ship, retries unsafely**. The verdict is HOLD with a score of 50. Each finding shows the design fact it read and a question for the author.
2. Press **Refund service: sound, one gap**. The verdict is "SHIP WITH CONDITIONS", for a rollback that was not rehearsed.
3. Under **2. Code review**, press **Charge retry loop**. You get three comments: a retry loop with no idempotency key, a call with no timeout, and no test in the change. Then press **Idempotent charge, with test**, which gets no comments.
4. Under **3. Incident debugging**, press **Checkout latency spike**. You see the first warning, the release just before it, retries as the cause and three actions.
5. Press **Ledger writes stall** for a different cause, or edit the log box and press **Analyse**.

## What it does

One page with three parts.

| Part | What you give it | What you get |
|---|---|---|
| Design review | One of the sample designs | A verdict, a score, findings and a decision |
| Code review | One of the sample changes | Comments that say what to change, or none |
| Incident debugging | A sample log, or your own with a WARN or ERROR line | That line's time and message, a release with an earlier or equal clock time, a likely cause and actions |

The page takes your own text only for logs. The API also accepts your own design facts and code lines.

## Why it is built this way

- **The verdict is a fixed rule.** A critical finding, or three high ones, means HOLD, and the same facts give the same verdict. The limit: it judges ten named facts that it is handed. It does not read a design document.
- **A finding shows where it came from.** A design finding prints the fact it read. A code comment gives a line number, except "no test", which covers the whole change. The code rules are text patterns that do not tell removed lines from added ones, so both get comments.
- **An unknown log is not guessed at.** The limit: there are three patterns, matched against the message text, and the first in the list wins.
- **No model and no outside service.** Plain Python does the judging, and the server keeps nothing between requests. A rule can only catch the shape of failure someone wrote down.

![A log analysed into the first warning, the release before it, the cause and the actions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-diff-incident-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] --> A[FastAPI app]
  A --> D[Design checks]
  A --> C[Code change rules]
  A --> I[Log analysis]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | One HTML file with its own script, no build step |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/design-diff-incident-desk
./run.sh setup
./run.sh test
./run.sh serve
```

Then open port 8055.

## Technical details

- **Design checks:** idempotency, call timeout, retry backoff with jitter, dead-letter queue, index on the hot query, stateless workers, service level target, metrics and traces, backward-compatible schema change and rehearsed rollback.
- **Score:** critical counts 3, high 2 and medium 1. The score is the share of that weight that passed.
- **Code rules:** they flag words such as `attempt` or `retry` when the change never mentions idempotency; `get` or `post` from `requests` or `httpx` with no `timeout=` on that line; a bare or catch-all exception line; a query just under a `for`; and no `def test_` line or spaced `assert` in the change. Other spellings pass, and the patterns can misfire.
- **Log format:** `HH:MM:SS LEVEL source message`. Lines in another format are skipped. A release is a line whose source is `deploy`.
- **API routes:** `GET /api/samples`, `POST /api/design`, `POST /api/diff`, `POST /api/incident` and `GET /health`.
- **Tests:** they cover each design check, the verdict rule, the code rules, one line number, the three causes and the API.
- **Not included:** sign-in, saved history, and reading a real repository or log store.
