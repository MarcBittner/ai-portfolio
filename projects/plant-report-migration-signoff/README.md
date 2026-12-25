# Plant report migration sign-off

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://plant-report-migration-signoff.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

A manufacturer moves its plant reports to a new data warehouse, and the new numbers do not
match the old ones. This app shows each figure that differs, the order lines behind it, and
what a teammate's fix would change before you merge it.

**Live demo: [plant-report-migration-signoff.demo.tanglement.ai](https://plant-report-migration-signoff.demo.tanglement.ai)**

All plants, customers, items and order lines are invented.

![The three plant reports with figures that differ from the old ones](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plant-report-migration-signoff/docs/main.webp)

## Try it

1. Press **Reset demo**. The page reads "0 of 27 figures match the old reports". Press the red Toledo, Sep 2026 figure under Net shipped revenue to see the order lines that differ and why.
2. Under **Team changes to review**, press **Preview** and then **Merge** on **Convert boxes to pieces**, **Leave out canceled lines**, **Leave out sales to our own companies** and **Measure on-time against the confirmed date**. The count reaches 5 of 27.
3. On **Shift ship times back 5 hours**, press **Merge**. The page refuses: order lines that are right today would move to the wrong month.
4. Type a line in the note box on that card and press **Send back**. A new change appears, **Use each plant's own time zone**. Press its **Merge** button. The count reaches 27 of 27.
5. Press **Sign off** on each of the three reports, then **Draft status note** for a message to the client.

## What it does

The app is one screen.

| Part | What it does |
|---|---|
| Three report tables | Net shipped revenue, units shipped and on-time delivery, by plant and month, with the old figure under each one that differs |
| Order lines panel | Opens from a figure and lists the lines the two loads count differently, with a reason for each |
| Team changes to review | Each fix with its author, their note and its SQL. Preview, merge or send back |
| Sign off | Marks one report as signed off once its figures match |
| Weekly note to the client | A short status note to the client, which a model may reword |

## How the AI is kept honest

A model has one job here: rewording the status note. Code does the rest.

- **The model is handed facts the code wrote.** The prompt is the finished template note, plus an instruction to add nothing. The limit: the instruction is not enforced, so code checks the draft.
- **A draft that leaves out a report name is thrown away.** A draft must also contain "old report" when the facts say to keep using it. The limit: the check looks for those words, not for what the sentence says about them.
- **The server refuses an early sign-off.** A sign-off request for a report that still differs gets an error, although the button stays clickable. This covers the figures at the moment of signing.
- **A fix that breaks a right line is refused.** Before a merge, the code checks each order line. If a line that matched in month, pieces and whether it counts would stop matching, the merge is refused. The on-time flag is left out of this check.

![The review panel next to the reports](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plant-report-migration-signoff/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] --> A[FastAPI routes]
  A --> E[Merge, sign-off and line checks]
  R[Old and new load rules in SQL] --> E
  D[Seeded order lines] --> S[(SQLite in memory)]
  E --> S
  A --> N[Status note]
  N -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Data | SQLite in memory, standing in for the warehouse |
| Time zones | A SQL function over the standard zoneinfo module |
| Page | One static HTML file |
| Model | Optional, a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn signoff.api:create_app --factory --port 8080
```

Set `LLM_GATEWAY_URL` to use a model for the note.

## Technical details

- **Data.** A seeded generator makes the order lines for September to November 2026, including night shipments around month end.
- **State.** One shared project lives in memory. Visitors share the merges. **Reset demo** or a server restart clears them.
- **Privacy.** The model call sends report names, counts and statuses.
- **Sending back.** Only the five hour shift comes back as a new change.
- **Tests.** pytest covers an early sign-off, the refused time shift, the good fixes, several line reasons and part of the note check.
- **Not included.** No connection to a real warehouse, reporting tool or business system, no sign-in and no access control.
