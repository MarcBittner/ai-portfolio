# SIEM ingest cut planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://siem-ingest-cut-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team pays for every gigabyte of logs it searches. When the bill has to come down,
the easy move is to drop the biggest logs, and some alarms then stop working without a word.
This app replays each alarm's test events through the planned filters and shows which ones die.

**Live demo: [siem-ingest-cut-planner-demo.tanglement.dev](https://siem-ingest-cut-planner-demo.tanglement.dev)**

All logs, rules, volumes and prices are invented.

![A proposed cut marked do not apply, with the detections it stops](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/siem-ingest-cut-planner/docs/screenshot.png)

## Try it

1. The page opens on the cut on the table. It reads **Do not apply: it breaks a retention rule**: volume falls from 3,635 to 1,845 GB a day, but 8 detections stop working.
2. Under **Detections under this cut**, open **Password spray from one address**. You see the filter that did it, one of its test events, and why keeping 1 failed sign-in in 10 is not enough.
3. Press **Find the cut that keeps detections**. It reads **Clear to apply**: 2,185 GB a day, under the 2,273 that the 2,500 tier allows after growth.
4. Press **2,000** under **Commit tier to sign**. Now one detection has to go, **Bulk object download by one role**, and the verdict asks for a named risk owner.
5. Press **Write the change record**. You get the decision, the yearly cost, what is given up, and the filter list. Both can be downloaded.

## What it does

| Part | What it does |
|---|---|
| Tier and growth | Set the volume the next contract can hold |
| Verdict | Blocked, short of the tier, needs sign off, or clear, with the reasons |
| Detections | Still fires, stops firing, turns noisy, not proven, or already broken |
| Filters | Tick any mix. Each one also shows what it breaks on its own |
| Volume by log source | Gigabytes a day before and after |
| Change record | A document to sign and a filter file to commit |
| Your own files | Paste or load rules, sources and filters, then **Replay my files** |

## Why it is built this way

- **A detection is proven by replay, not by its log source name.** Each rule carries test events. They go through the filters, then through the rule, including counts inside a time window.
- **Sampling gets a probability.** A rule that needs ten events cannot count on one event in ten. The app works out the chance the rule still fires, and below 95% it counts as lost.
- **No test means no clearance.** A rule without a test case blocks any cut that changes its log source. A rule that already fails is reported as broken and is not blamed on the cut.
- **The plan is the best allowed one, not a guess.** Every mix of filters on each log source is replayed, then the sources are combined. It gives up as little detection weight as possible, with the fewest filters. Critical weighs 8, high 4, medium 2, low 1, doubled when a rule is the only one for its ATT&CK technique.
- **Retention is a hard limit.** The planner never drops or samples a source marked to be kept. It may archive it, at a price, and archived events raise no alert.

![Why one detection stops firing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/siem-ingest-cut-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|rules, sources, filters| A[FastAPI]
  A --> M[model.py: read and check the YAML]
  M --> R[replay.py: events through filters and rules]
  R --> P[planner.py: best allowed mix]
  R --> D[record.py: change record and filter file]
  P --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic, PyYAML |
| Rules | A subset of the Sigma format, evaluated by `sigma.py` |
| Page | Plain HTML, CSS and JavaScript, no build step |
| Tests | pytest, with cases small enough to check by hand |

No language model and no database.

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest -q
python -m uvicorn cutplanner.main:app --port 8080
# or
docker build -t siem-ingest-cut-planner . && docker run -p 8080:8080 siem-ingest-cut-planner
```

## Technical details

- **Privacy:** each request carries its own files. Nothing a visitor sends is written to disk. The server keeps the last few parsed file sets in memory to answer faster.
- **Input limits:** 200 KB a file, 80 rules, 40 filters, 8 filters on one source, 200 events in a test. A replay stops after 8 seconds. YAML aliases are refused.
- **Sigma subset:** field matches with `contains`, `startswith`, `endswith`, `all`, `gte`, `lte` and wildcards, conditions with `and`, `or`, `not` and `1 of`, and `event_count` or `value_count` correlation. Anything else is refused by name.
- **Sampling maths:** exact for single events and for up to 10 sampled events in a count. Above that it is estimated from 2,000 seeded trials.
- **Volume:** projected from the sample events of each event type, not measured on a live pipeline.
- **Data:** 23 rules, 8 log sources and 21 filters in `src/cutplanner/sample`.
- **Not included:** reading a live SIEM, pushing filters to a pipeline, sign-in, history.

The main limit: a rule is only as proven as its test cases. An attack that looks unlike them can still be lost.
