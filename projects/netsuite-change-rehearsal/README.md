# NetSuite Change Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://netsuite-change-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An outside partner changes your NetSuite, and one wrong line can stop orders without an error message.
This tool replays a week of orders through the partner's files before they go live. It says which
changes can go tonight, which must wait, and what would make them safe.

**Live demo: [netsuite-change-rehearsal-demo.tanglement.dev](https://netsuite-change-rehearsal-demo.tanglement.dev)**

All orders, customers and changes are invented.

![The release screen: one change may go, four are on hold](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/netsuite-change-rehearsal/docs/screenshot.png)

## Try it

1. Read the advice: release CR-124, hold 4. The table shows that 33 orders would stop by mistake if all five went live.
2. Press **See why** CR-118 is on hold. The partner's rule holds 8 orders that Finance did not ask to hold. Press **Put in the correction**. The change turns green.
3. Press **Next on hold** for CR-121. Two connectors do not send a field that becomes required. Press **Put in the correction**.
4. Press **Next on hold** for CR-126. It is fine alone, but its file undoes CR-124, so 10 western orders would sit unseen. Correct it, and do the same for CR-129.
5. Press **Back to the release**, then **Copy the release note**. It lists the order, the edits the partner must make, and how to undo each change without losing an earlier one. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Release | The advice, how far the orders get, the list of changes, and the note for the partner |
| Files in this change | The partner's files against production, with an editor and upload |
| Acceptance test | Which orders should change, and what must be true of them afterwards |
| Orders | The week of orders, to replace with your own CSV |
| Production today | The files the changes are compared with |

## Why it is built this way

- **Orders go through the real files.** The tool reads the workflow, field, role and script objects of a SuiteCloud project, and runs the script's `beforeSubmit`. It covers sales orders up to the warehouse feed, not shipping or billing.
- **Combinations are tried, not only single changes.** Two changes can be safe apart and break orders together. The tool rehearses each combination of up to 7 changes and picks the safe one worth the most.
- **What it cannot read is held.** A saved search export, an unknown field, a workflow for some channels only or a script that does not finish puts the change on hold with the reason. The replay is a model, so sandbox testing is still needed.
- **A correction is shown only after it passed.** The tool drafts the edit from the request and from today's file, then rehearses it. If the draft fails, it says that no correction was found.
- **Weaker controls count too.** A change is held if orders that Finance approves by hand would slip through, or if one role could set up a vendor and pay it. Three pairs of permissions are checked.

![CR-126 is fine alone but undoes CR-124, with the merged file as the correction](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/netsuite-change-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[FastAPI: page and /health] --> P[React page]
  P -->|orders, files, changes| W[Web worker]
  W --> S[Read files into a setup]
  S --> R[Replay each order]
  R --> C[Compare with today, try combinations]
  C -->|advice, findings, corrections| P
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite 6 |
| Rehearsal | TypeScript in a web worker, `fast-xml-parser` for the XML |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd projects/netsuite-change-rehearsal/web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
python -m uvicorn changerehearsal.main:app --port 8080
```

## Technical details

- **Privacy:** files and orders stay in the browser tab. The page has no upload address on the server. Edits are kept in session storage until the tab closes.
- **Scripts:** a partner's script runs in the worker, whose security policy blocks network connections. A rehearsal is cut off after 6 seconds, and the script that was running is named.
- **Order of steps:** connector mapping, required fields, `beforeSubmit` scripts, approval workflow, warehouse feed. A script that fills a required field itself is still reported.
- **Conditions:** AND, OR, NOT, IN, BETWEEN, IS NULL and comparisons, with a blank treated as unknown as in SQL. Other syntax is held.
- **Feeds:** saved search exports are encoded, so the warehouse feed is given as a SuiteQL file.
- **Data:** 40 orders in `web/src/sample/orders.csv`. The limit is 1000 orders.
- **Tests:** the expected counts for the sample were worked out separately from the order list.
- **Not included:** a connection to a NetSuite account, `afterSubmit` scripts, client scripts, sign-in.
