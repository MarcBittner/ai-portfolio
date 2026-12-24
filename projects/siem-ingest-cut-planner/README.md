# SIEM ingest cut planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://siem-ingest-cut-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team pays for every gigabyte of logs it searches. When the bill has to come down,
the easy move is to drop the biggest logs. Some alarms then stop without a word.
This app replays each alarm's test events through the planned filters and shows which ones die.

**Live demo: [siem-ingest-cut-planner-demo.tanglement.dev](https://siem-ingest-cut-planner-demo.tanglement.dev)**

All logs, rules, volumes and prices are invented.

![The proposed cut marked do not apply, with the detections it stops](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/siem-ingest-cut-planner/docs/screenshot.png)

## Try it

1. The page opens on a proposed cut. It reads **Do not apply: it breaks a retention rule**. Volume falls from 3,635 to 1,845 GB a day, but 8 detections stop.
2. Under **Detections under this cut**, open **Password spray from one address**. The rule needs 10 different accounts within 10 minutes. With 1 failed sign-in in 10 kept, about 1.4 of the 14 test events get through.
3. Press **Find the cut that keeps detections**. It reads **Clear to apply: no working detection is lost**. Volume is 2,185 GB a day, under the 2,273 that the 2,500 tier allows after 10% growth.
4. Press **2,000** under **Commit tier to sign**. One detection has to go, **Bulk object download by one role**, and the page asks for a named risk owner.
5. Press **Write the change record**. You get a record with the yearly cost and what is given up, and a filter file. Both can be downloaded.

## What it does

| Part | What it does |
|---|---|
| Tier and growth | Set what the next contract can hold |
| Verdict | Do not apply, not enough, needs a risk owner, or clear, with the reasons |
| Detections | Still fires, stops firing, turns noisy, not proven, or already broken |
| Filters | Tick a mix. Each filter also shows what it breaks on its own |
| Volume by log source | Gigabytes a day before and after |
| Change record | A document to sign, and a filter file headed by the decision |
| Your own files | Paste or load rules, sources and filters, then **Replay my files** |

## Why it is built this way

- **A detection is proven by replay, not by its log source name.** Each rule carries test events. They go through the filters, then through the rule and its time window. The proof covers those events only.
- **Sampling gets a probability.** A rule that needs ten events cannot count on one event in ten. The app works out the chance its test still fires. Below 95% the rule counts as lost.
- **No test means no clearance.** A rule without a test case blocks a clear verdict when a cut changes the volume of its log source.
- **The plan gives up the least detection weight.** It replays the allowed mixes per log source, then combines the sources. Ties go to fewer filters. Critical weighs 8, high 4, medium 2, low 1, doubled when a rule is the only one for its ATT&CK technique.
- **Retention is a hard limit for the planner.** It does not drop or sample a source marked `retain`. It may archive events at a price, or trim fields. Archived events raise no alert.

![The 2,000 tier: one detection given up, with the filter and the test event](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/siem-ingest-cut-planner/docs/detail.png)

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
| Tests | pytest, with cases worked out by hand |

No language model, no database.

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

- **Privacy:** each request carries its own files. Visitor files are not written to disk. The last few stay in server memory.
- **Input limits:** 200 KB a file, 80 rules, 40 filters, 8 filters on one source, 200 events in a test. A replay stops after 8 seconds. YAML aliases and unknown keys in the sources and filters files are refused.
- **Sigma subset:** field matches with `contains`, `startswith`, `endswith`, `all`, `gte`, `lte` and wildcards, conditions with `and`, `or`, `not` and `1 of`, and `event_count` or `value_count` correlation. Other modifiers and `timeframe` are refused by name.
- **Sampling maths:** exact for single events and for up to 10 sampled events in a count. Above that, 2,000 seeded trials.
- **Volume:** projected from sample events, not measured.
- **Weights:** a judgement. If two rules for one technique both go, the page lists it as uncovered.
- **Data:** 23 rules, 8 log sources and 21 filters in `src/cutplanner/sample`.
- **Not included:** reading a live SIEM, pushing filters to a pipeline, sign-in, history.

The main limit: an attack that looks unlike a rule's test cases can still be lost.
