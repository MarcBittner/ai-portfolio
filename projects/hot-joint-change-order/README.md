# Hot joint: which other cabinets, and what to change

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hot-joint-change-order-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

One power cabinet ran hot at a customer. The engineer who answers for shipped products has to know
which others will, and what to change. This app traces the part through the build records, checks
the cause against a second suspect and drafts the change order for a person to approve.

**Live demo: [hot-joint-change-order-demo.tanglement.dev](https://hot-joint-change-order-demo.tanglement.dev)**

The cabinet, its parts, the plant, customers, readings, prices and the safety file are made up.

![The trace, the four groups and the change order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hot-joint-change-order/docs/screenshot.png)

## Try it

1. With **Field report** 1 chosen, press **Follow this failure**. You read: the same spring washer is in 96 other cabinets, and 17 more may have it. A cut by build date would open 11 for nothing and miss 8.
2. Under **Repaired with spare kits**, press **PC-1044**. You see the way from the report to a spare kit sent into an older cabinet.
3. Press **Keep the washer, tighten harder**. It is the cheapest and quickest ($41,890, 4 weeks) and it is refused. The safety file fixes the tightening, and the joint failed the heat test.
4. Press **Go back to the first washer**, fill **Your name**, keep **Your role** and press **Approve this order**. The order is frozen with a number and fingerprint. Get **Download parts list (CSV)** or **One-page print**.
5. Choose field report 2 and press **Follow this failure**. It reads **Not yet** and names five cabinets to check.

**Reset sample data** starts again. **Show me in 4 steps** walks the same path.

## What it does

| Part | What it does |
|---|---|
| Trace | Follows washer batches through work orders, notes per cabinet and spare kits |
| Washer or tool | Splits the checked cabinets into four groups and runs an exact test on each comparison |
| Three repairs | Cost and weeks side by side: one can be approved, one is refused, one is held |
| Change order | Parts list old and new, stock and cabinets, cost lines, bench test, approval |
| Practice count | 60 cases with a hidden cause: 41 right, 3 wrong, 16 "cannot tell yet" |

## Why it is built this way

- **Built-in parts, not dates.** Both washers lay in the same bins for weeks. A work order that took both, with no note, puts its cabinets under "may have it, look first".
- **Two suspects are separated.** Most second washers went in at one station with its own tool. Washers are compared within a station and stations within a washer, with Fisher's exact test. A group under five cabinets means "cannot tell".
- **A cool joint at low load proves nothing.** Heat grows with the square of the current. Readings under 40 % load count for neither side. That limit is this made-up product's own.
- **The server refuses, not just the page.** An approval is refused when the washer or tightening value is not in the safety file, or the test is missing or failed. Tests send such requests directly.
- **The practice cases can go wrong, and do.** Three verdicts are wrong. In 43 of 44 cases that got a list, the list held every affected cabinet. The deciding code cannot import the hidden answers.

![The refused repair and the test table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hot-joint-change-order/docs/detail.png)

## Who runs it this way

Opened while building: [SciPy](https://pypi.org/project/scipy/), whose `fisher_exact` documents the exact test for a two by two table. The app's own few lines are tested against it and its published example.

The four pages below **could not be opened** from the build machine. What is said of them comes from search result excerpts only.

- [IAEI Magazine, answers by UL](https://iaeimagazine.org/magazine/2001/2001november/modifications-affect-ul-listing): the mark applies to products as originally manufactured.
- [UL on recognized components](https://www.ul.com/thecodeauthority/knowledge/ul-component-recognition-classification): components have conditions of acceptability.
- [Oracle Engineering manual](https://docs.oracle.com/cd/A60725_05/html/comnls/us/eng/ref03.htm): a change order says what happens to stock and work in process.
- [EC&M on spring washers](https://www.ecmweb.com/content/article/20890080/how-to-use-belleville-washers-correctly): their use in bolted electrical joints.

## Architecture

```mermaid
flowchart LR
  G[generate.py, fixed seed] --> C[CSV exports]
  C --> R[records.py, SQLite]
  R --> T[trace.py]
  R --> S[suspects.py]
  T --> A[analysis.py]
  S --> A
  A --> O[order.py: draft and approval rules]
  O --> W[server.py]
  P[practice.py] --> G
  P --> A
  W --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 standard library |
| Records | SQLite in memory, loaded from CSV |
| Page | Plain HTML, CSS, JavaScript and SVG, no build step |
| Tests | pytest, ruff, SciPy as a reference |
| Container | Docker, `python:3.11-slim` |

No language model takes part.

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/hot-joint-change-order
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m hotjoint
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** a typed name stays in memory, in that visitor's own copy, until reset or restart.
- **Limits:** request bodies to 4 KB, names to 60 characters, 500 visitor copies, five approvals each. No sign-in, so the role is whatever the visitor picks.
- **Data:** part lists and work records are CSV files shaped like common parts and ERP exports. Neither Arena nor NetSuite is connected or has been tried.
- **Tests:** mixed batches, spare kits, both counts by date, four groups, low load, three repairs, direct approval requests, practice cases.
- **Assumptions:** sites survey all electrical gear in a set month, so young cabinets can have readings. Bench record and safety limits are invented and quote no standard.
- **Left out:** field report board, trend charts, purchasing, messages to customers, scores for people.
- **Choice:** fixed rules and an exact test, not a model. A fitted model could weigh more causes but would be harder to check on counts this small.
- **Ten times the size:** keep records in a server database, compute the trace when records change, and store approvals durably.
- **People's data:** only the typed name, on this server. A real system would hold approver names and customer sites, under the privacy law where they are.
- **Site work:** power off, by a qualified person, and the safety lab is asked first. This is a careful reading, not legal advice.
