# Partner claims feed desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://partner-claims-feed-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A health partner sends member lists and claims as files and as single messages. Files arrive
cut off, corrections arrive out of order and programs stop halfway. This app shows how each
case is handled so the totals for each medical practice stay right.

**Live demo: [partner-claims-feed-desk.demo.tanglement.ai](https://partner-claims-feed-desk.demo.tanglement.ai)**

All members, practices and claims are invented.

![The feed desk with practice totals and claim lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-claims-feed-desk/docs/main.webp)

## Try it

1. Press **Load roster**, **Load claims file**, then **Run worker**. One claim names a member who is on no roster and ends in the dead letter table.
2. Press **Load roster addendum**, **Run worker**, **Redrive dead letters**, then **Run worker again**. That claim now appears under claim lines.
3. Press **Truncated file**, then **Renamed column**. Each file is held, with the reason.
4. Press **Adjustment (v3)**, **Late older v2**, then **Run worker, crash once**. Claim C3 ends at version 3.
5. Press **Tampered event**. It is rejected for a bad signature.

## What it does

| Part | What it does |
|---|---|
| Batch files | Reads pipe-separated roster and claims files with a count line at the end |
| Events | Takes one signed claim record at a time |
| Worker | Applies queued records, retrying a claim that is still waiting |
| Dead letters | Holds records that used up their tries, with a button to send them back |
| By practice | Members, live claim lines, paid amount and emergency lines per practice |
| Processing log | Shows the latest 40 entries |
| Design page | A written note on failures, trade-offs, scaling and a cloud mapping |

## Why it is built this way

- **A file with a wrong header or count is held whole.** Nothing from it is queued. The limit: a row with the wrong number of fields passes this gate and fails later on its own.
- **A repeat of an accepted file is skipped.** The app remembers a hash of each accepted file in your session. The limit: a file with one changed byte counts as new, and a session that grows very large starts again empty.
- **An older or equal version changes nothing.** The database updates a claim line when the incoming version is higher. The limit: a correction sent under the same version number is ignored too.
- **A claim waits for its member.** It is tried three times, with a longer wait each time on a simulated clock, then parked as a dead letter. The limit: waiting is simulated, so the worker does not pause.
- **An event must carry a matching signature.** The app checks it against the body before queueing. The limit: the sample secret is written in the code.

![The dead letter table and the processing log after the sample run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-claims-feed-desk/docs/after.webp)

The queue copies a cloud message queue: a message that is not acknowledged is delivered again
and moves aside after three deliveries. Two queue tests run against both the in-memory queue
and a mocked cloud queue. The live page uses the
in-memory one.

The crash button makes the worker skip removing the first message it applies, as if it had
stopped there. The message is delivered again. For a claim, the second write changes nothing.

## Architecture

```mermaid
flowchart LR
  F[Batch file] --> P[File checks]
  E[Signed event] --> S[Signature check]
  P --> Q[Queue]
  S --> Q
  Q --> W[Worker]
  W --> D[SQLite in memory]
  W -->|after three tries| X[Dead letters]
  D --> V[Practice totals]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and uvicorn |
| Database | SQLite, held in memory |
| Queue | A queue in memory, with an Amazon SQS version in the code |
| Screen | One HTML page with its script inline |
| Tests | pytest, with boto3 and moto for the queue contract |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/partner-claims-feed-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn pcf.api:app --port 8080
```

Then open port 8080 on your machine.

## Technical details

- **Privacy:** there are no accounts. Each page load gets a random session id with its own queue and database, and the server keeps at most 200 sessions.
- **Webhook:** events can also be posted to /webhooks/claims with the signature and session headers. Bodies over 4096 bytes are refused.
- **Money:** paid amounts are stored in cents.
- **Limits:** some malformed values in a signed event, such as a list as the action with the other fields filled, make the worker request fail with a server error. A session with more than 200 queued messages or 2000 log entries is started afresh.
- **Data:** the sample files and events are written into the code.
- **Not included:** real partners, stored secrets, a running cloud queue or a durable database.
