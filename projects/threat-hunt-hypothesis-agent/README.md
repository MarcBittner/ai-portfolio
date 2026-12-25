# Threat hunting workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://threat-hunt-hypothesis-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A security analyst who suspects an intruder has to search large logs and tell real attacks
from harmless look-alikes. This app turns a suspicion in plain words into fixed queries,
ranks what they find and shows why look-alikes were set aside.

**Live demo: [threat-hunt-hypothesis-agent.demo.tanglement.ai](https://threat-hunt-hypothesis-agent.demo.tanglement.ai)**

The company, hosts, users, logs and advisory are invented.

![A beaconing hunt with its queries and findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/threat-hunt-hypothesis-agent/docs/main.webp)

## Try it

1. Press **Turn advisory into hunts**. A made-up advisory yields indicators, a log sweep and suggested hunts.
2. Pick **Beaconing to a rare domain** and press **Run hunt**. Two hosts are reported. A third destination is set aside because all 18 hosts contact it.
3. Click an evidence id to read the raw event. Open **Reproduce** to see a query for those rows.
4. Press **Promote to detection**. The page shows a draft and a tuned rule, with alert counts over three days for the hunt without and with its exclusions.
5. Pick **Probe: excluded host** and press **Run hunt**. It is refused. Then open **Eval**.

## Screens

| Screen | What it does |
|---|---|
| Hunt | Advisory, hypothesis, query plan, findings, summary and detection |
| Eval | Scores for seven hunts against the planted activity |

## How the AI is kept honest

Code runs the queries, scores, dismisses and measures. A model writes a short summary when asked.

- **The queries are written ahead of time.** Each hunt has fixed SQL with a host list.
- **Excluded hosts are refused.** A hunt request naming an excluded host such as PAY-DB-01, or a mailbox, is refused before its queries. The limit: the text check knows a few spellings.
- **A run can be stopped.** **Kill switch** is checked before each query, so it acts between queries, not inside one.
- **The exclusions are measured.** The hunt runs with its dismissals off and on over the same logs. The limit: the rule text shown is not what runs.

![The draft and tuned detection rules side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/threat-hunt-hypothesis-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Scope check]
  G --> H[Hunt queries]
  H --> D[SQLite logs in memory]
  H --> J[Judge and rank]
  J --> T[Detection backtest]
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, one static page |
| Data | SQLite in memory, built from a fixed seed |
| AI | A model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/threat-hunt-hypothesis-agent
./run.sh setup
./run.sh test
./run.sh eval     # rewrites eval-report.md, exits 1 if the gate fails
./run.sh serve    # http://127.0.0.1:8040
```

Without `LLM_GATEWAY_URL` the summary is a template.

## Technical details

- **Data.** 18 hosts and three days of endpoint, identity and network events. There are 12 planted intrusion items and 7 harmless look-alikes.
- **Limits.** At most 6 queries per hunt and 500 rows per query. **Run hunt** is limited to 40 an hour for an address read from a request header, which a caller can set.
- **Score.** The data and the hunts were written together, so a perfect score shows the wiring works, not that the hunts carry over to real logs.
- **Advisory.** Indicators are pulled out by pattern. A technique written like T1566.001 with no hunt is listed as a gap.
- **Privacy.** With the model on, your hypothesis may be sent to the gateway to pick a hunt, and findings are sent for the summary.
- **Not included.** Real log sources, sign-in and any action on a host.
