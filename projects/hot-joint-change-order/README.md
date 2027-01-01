# Hot joint: which other cabinets, and what to change

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hot-joint-change-order.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

One power cabinet ran hot at a customer. The engineer who answers for shipped products has to know
which others will, and what to change. This app traces the part through the build records, checks
the cause against a second suspect and drafts the change order for a person to approve.

**Live demo: [hot-joint-change-order.demo.tanglement.ai](https://hot-joint-change-order.demo.tanglement.ai)**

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
| Trace | Follows washer batches through work orders and spare kits |
| Washer or tool | Four groups of checked cabinets and an exact test |
| Change order | Three repairs side by side, parts list, cost, bench test, approval |

## Why it is built this way

- **Built-in parts, not dates.** A work order that took both washers, with no note, puts its cabinets under "may have it, look first".
- **Two suspects are separated.** Washers are compared within a station and stations within a washer, with Fisher's exact test. A group under five cabinets means "cannot tell".
- **A cool joint at low load proves nothing.** Readings under 40 % load count for neither side. That limit is this made-up product's own.
- **The server refuses, not just the page.** No approval without an allowed washer, the file's tightening value and a passed test.
- **The practice count shows misses.** Of 60 cases: 41 right, 3 wrong, 16 "cannot tell yet". In 43 of 44 lists, every affected cabinet was there.

![The refused repair and the test table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hot-joint-change-order/docs/detail.png)

## Who runs it this way

All opened on 2027-01-01:

- [UL answers in IAEI Magazine](https://iaeimagazine.org/magazine/2001/2001november/modifications-affect-ul-listing): "The UL Mark applies to products as they were originally manufactured."
- [UL on recognized components](https://www.ul.com/thecodeauthority/knowledge/ul-component-recognition-classification): a component has conditions of use, and using it outside them can void the certification.
- [Oracle Engineering help](https://docs.oracle.com/cd/A60725_05/html/comnls/us/eng/ref03.htm): a change order says what happens to stock and work in process.
- [EC&M](https://www.ecmweb.com/content/article/20890080/how-to-use-belleville-washers-correctly): spring washers in bolted electrical joints, which way up, tightening in stages. Its 55 foot-pounds is an example there and only an example here.
- [SciPy fisher_exact](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.fisher_exact.html): the exact test for a two by two table. The app's own lines are tested against it.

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

- **Privacy:** a typed name stays in memory, in that visitor's own copy.
- **Limits:** short requests and names, 500 visitor copies, no sign-in.
- **Data:** CSV files shaped like parts and ERP exports. Neither Arena nor NetSuite is connected or has been tried.
- **Tests:** trace, both date counts, four groups, low load, three repairs, direct requests, practice cases.
- **Assumptions:** sites survey all electrical gear in a set month. Bench record and safety limits are invented.
- **Left out:** report board, trend charts, purchasing, customer messages, scores for people.
- **Choice:** fixed rules and an exact test, not a model, which would be harder to check on small counts.
- **Ten times the size:** a server database, stored approvals, traces computed when records change.
- **People's data:** a real system would hold approver names and customer sites, under local privacy law.
- **Site work:** power off, qualified person, safety lab asked first. Not legal advice.
