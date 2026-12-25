# Check a threat hunting query before it can raise an alarm

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A security team that protects a set of Mac laptops can ask a language model to turn a
threat warning into a database query. A wrong query can stay silent or flood people with
false alarms. This app tests the query on sample logs before anyone may switch it on.

There is no live demo: run it on your own machine with the commands under Run it.

The laptops, logs, attack and threat notes are invented.

![A verified hunt with its checks and matching events](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/macos-hunt-verifier/docs/main.webp)

## Try it

1. Open http://localhost:8000 and press **Verify**. The preloaded query for the fake updater shows four passed checks and the events it matched.
2. In the list of queries that must be refused, pick "Invented indicator". The check on indicators fails.
3. Press the fake updater button again, then **Verify**, then **Enable alert (simulated)**. It is refused. Press **Approve**, enable again and click a laptop to see its timeline.
4. Under Log coverage press "Without firewall". The command-and-control hunt reads blind.
5. Press **Run eval on three unseen days** to score the sample queries on three other days and try the bad ones.

## What it does

| Part of the page | What it does |
|---|---|
| Pick the threat | Four threat notes, each with its log table |
| Draft the query | A model draft, a reviewed sample query, or a second try with the failures sent back |
| Verify | Up to four checks and, for a safe query, matched events marked attack or benign |
| Approve and alert | An approval, simulated alerts and a timeline for one laptop |
| Log coverage | What each hunt still finds with one log source missing |
| Eval | Sample queries on three other days, bad queries, and your audit log |

## How the AI is kept honest

- **The query runs in a fenced database.** An SQLite authorizer allows reads of the four log tables and a short list of functions, with a step budget and a cap of 500 rows. The limit: memory, and time inside one function call, are not capped.
- **Accuracy is checked on a second day.** Precision and recall must reach 0.8 on the first day and on one more. The limit: both days come from the same generator, so the attack looks alike.
- **An alert needs an approval.** A query that failed a check cannot be approved, and one with no approval cannot be enabled. The limit: this is not a sign-in.
- **The alert note's digits are checked.** A model note with a lower-case laptop name such as mac-07, or a run of digits, that is not in the facts is replaced by a template. The limit: the number 30 and a wrong statement in words get through.

![A query refused for an indicator the note never mentions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/macos-hunt-verifier/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> D[Draft and note]
  D -.->|optional| G[Model gateway]
  A --> V[Checks]
  V --> S[In-memory SQLite logs]
  A --> L[Approvals and audit log]
```

## Stack

| Layer | Used |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Logs | SQLite in memory |
| Page | One HTML file with its own script |

## Run it

You need Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
python -m huntverify.verify          # scores the sample queries
uvicorn huntverify.api:app           # http://localhost:8000
```

For model drafts and notes, set `LLM_GATEWAY_URL` to a chat gateway that takes requests with no model name or key. Without it, the reviewed sample query is used.

## Technical details

- **Data:** seeded days of logs for 30 laptops: process events, file events, launch items and firewall flows. Each day holds a planted attack and harmless activity that looks like parts of it.
- **Checks:** a query must return a column named `event_id`. It is run on the first day for the table you see, and on the second day for the other score.
- **Timeline:** events on one laptop within 30 minutes of the match, from the four sources.
- **Privacy:** there is no sign-in. With a gateway set, the threat note, the table columns or alert facts, any query sent back with its failed checks and the visitor's address are sent to it.
- **Storage:** approvals and the audit log are held in memory and a restart clears them.
- **Tests:** `pytest -q` covers the query fence, the checks, approval and the alert note.
- **Not included:** real logs, real threat notes or a connection that sends alerts.
