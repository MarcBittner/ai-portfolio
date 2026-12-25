# TV airing restatement ledger

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tv-airing-restatement-ledger-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A TV buyer reports a week of spend to a client. Then stations send their airing logs late, twice, or corrected, and the total moves. This page shows which message moved which dollar, and holds the corrected report until the logs agree.

**Live demo: [tv-airing-restatement-ledger-demo.tanglement.dev](https://tv-airing-restatement-ledger-demo.tanglement.dev)**

The campaign, the stations and the amounts are invented.

![A sent report of $21,780 next to the ledger now, with the hold and the messages that changed it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tv-airing-restatement-ledger/docs/screenshot.png)

## Try it

1. Read the three totals. The sent report says $21,780, the ledger now says $21,190, and the table names the messages in between. **Send corrected report** is refused, because one station log is missing.
2. Press **Deliver next message**. An old log arrives after its own correction. The ledger does not move. A pipeline where the last file overwrites the others would add $950.
3. Press **Deliver next message** twice more. The missing log clears the hold. Then a second file with the same revision number contradicts it, and the hold is back.
4. Press it once more. Revision 2 settles the day. **Send corrected report** now files version 2, and version 1 stays as it was sent.
5. Press **Replay in 100 orders**. The ledger ends at one result. Overwriting ends at many.

## What it does

| Part | What it does |
|---|---|
| Ledger now | Its total beside the sent version and beside what overwriting would report |
| Next message in the queue | Delivers late, conflicting and corrected station logs, one at a time |
| What each message changed | The money and the spots that each delivery moved, by order line |
| Does the arrival order matter? | Files the same messages again in shuffled orders with repeats |
| Order lines | Ordered and aired spots, and the evidence for each airing |
| Use your own messages | Takes stations, orders, logs and detections as JSON lines |

## Why it is built this way

- **Arrival order does not decide the money.** The highest revision speaks, not the latest file. Messages are stored once and each delivery is stored beside them, so a repeat changes nothing. The comparison follows the same rules except this one. It still trusts the revision number a station gives.
- **A contradiction is held, not guessed.** Two different files with one revision number are both set aside. The day falls back to an older agreed log, or to detections, and the report waits for a higher revision.
- **The changes add up.** The ledger is worked out before and after each delivery since the sent version. The steps are the differences, so their sum is the whole change. Which message gets the credit does depend on the order they came in.
- **One airing is paid once.** A log entry and a detection pair when they are at most 180 seconds apart, with as many pairs as possible. Once a log is in, it decides what is paid. A detection it lacks becomes a question to the station.
- **The model may word the note, not the figures.** A note with a dollar amount that is not in the ledger, or without one of the changed lines, is thrown away for a fixed template. The page says which one you read. The check does not see a right amount beside the wrong words, so a person reads the note first.

![The full path: a conflict held and cleared, and 100 shuffled replays that end in one ledger](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tv-airing-restatement-ledger/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  S[Logs, detections, orders] --> P[Read and check]
  P -->|unreadable| R[Refused, with reason]
  P --> D[(SQLite: messages and deliveries)]
  D -->|winners.sql| L[Pair, place on lines, add up]
  L --> B[Change per message]
  L --> G[Hold or send] --> V[Sent versions]
  B --> N[Client note: model or template]
```

## Stack

| Layer | Choice |
|---|---|
| Server and rules | Python 3.11, FastAPI, uvicorn |
| Data | SQLite, window functions in `winners.sql`, tables in `schema.sql` |
| Page | HTML, CSS and JavaScript without a build step |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn airledger.main:app --app-dir src --port 8080
```

## Technical details

- **Time:** detections come in UTC, logs in the station's broadcast day of 06:00 to 30:00. The sample week includes the night the clocks go back.
- **Placing spots:** an airing goes to the narrowest time window with room. An earlier spot moves to another line when that makes room for one more.
- **Privacy:** each visitor has a separate copy. The server keeps pasted messages until it restarts or 300 copies used more recently push it out.
- **After a sleep:** the browser keeps your steps and the server repeats them, which gives the same ledger.
- **Limits:** 400 messages, 1,500 logged spots and 200 KB per copy, unreadable lines included in the 400. A report covers the whole campaign, not one week of several.
- **Model:** `LLM_GATEWAY_URL` points at an OpenAI-compatible address, with `LLM_MODEL` and `LLM_API_KEY` if needed.
- **Not included:** sign-in, a real queue, station file formats, and response or audience data.
