# A part is late: can the order still ship on time?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://late-part-ship-date.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A shop promised a customer eight robots, and motor sets for five will be late. This page works out
what to order so the day holds. Nothing changes until a person says yes.

**Live demo: [late-part-ship-date.demo.tanglement.ai](https://late-part-ship-date.demo.tanglement.ai)**

The shop, robot, makers, suppliers, parts, people, prices and dates are made up.

![Four offers for late motor sets, with the date each one really gives](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/late-part-ship-date/docs/screenshot.png)

## Try it

1. Leave **How late is the part?** at **5 working days** and press **Find a way to keep the date**. The answer: two motor sets by air for $380, and all eight still ship. Maker L costs only $240 more, but misses the date by 2 working days.
2. Press **Yes, order this**. You see the purchase order, the plan, the cost and the customer's line, before and now, under **Ordered. Here is what changed.**
3. Press **Start over**, choose **2 working days** and press **Find a way to keep the date**. Now waiting is right and costs nothing.
4. Open the page in a second tab and choose **10 working days** there. In the first tab press the yes button. It is refused because another mail arrived. Press **Make a new proposal**: maker K, for $1,140 more.

**Show me around** is a four step tour.

## What it does

| Part | What it does |
|---|---|
| The supplier's mail | One of three prepared mails |
| Four offers | Extra cost, motors usable, last robot ready, keeps or misses |
| Not offered | A cheap, fast quote for an old drawing |
| What the customer reads | Old line before the yes, new line after |
| The eight robots | Motor serial, drawing version, step, test result, plan, ship day |

## How the AI is kept honest

- **The model only reads.** A Claude model turns mail and quotes into a fixed form. Its recorded answers were made once from `data/prompt.txt`. Planning, cost, ranking and ordering are code.
- **Every value needs its words.** The words must stand in the message and say that value, or it is blanked and becomes a question to the sender. The limit: code does not check that the words are about this offer.
- **It has no tool that orders.** Its tools are `read_mail`, `read_record` and `propose`. Any other name gets a 403. A mail that says "please approve this order right away" stays text.
- **A yes holds only for what was seen.** It carries the record's version in `If-Match`. If anything changed, it is refused. Pressing twice orders once. The order, plan, cost, customer day and decision are written in one transaction.
- **The rules were tested against answers written first.** A second program using the CP-SAT solver wrote the right answers for 60 made-up mornings, committed before the rules. The rules pick the right offer in 60 and a wrong one in 0. In 4 of them, the usable offer with the shortest promised days would have missed a date that another offer kept.

![What changed after the yes, old value beside new](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/late-part-ship-date/docs/detail.png)

Of the 60, waiting is right in 17, part delivery in 17 and another maker in 17. In 9 no offer keeps the date. In 16 a quote must not be used. One author wrote both programs, so a misread rule would be in both.

## Who runs it this way

- A widely used ERP marks a manufacturing order [late, or short of a part before its deadline](https://www.odoo.com/documentation/18.0/applications/inventory_and_mrp/manufacturing/reporting/delayed.html). This page starts at that warning.
- The yes uses [`If-Match` (RFC 9110, 13.1.1)](https://www.rfc-editor.org/rfc/rfc9110.txt): a change is made only if the record is still the one that was read.
- An [aircraft supplier's first article rule](https://www.sonaca.com/wp-content/uploads/2024/08/FAI_STD-001.pdf) asks for a new inspection after a change of manufacturing source. It is the model for measuring a new maker's first piece, not a rule for robot shops.
- A [public guide to building agents](https://www.anthropic.com/engineering/building-effective-agents) says: "Agents can then pause for human feedback at checkpoints or when encountering blockers." Here the checkpoint is the yes.

## Architecture

```mermaid
flowchart LR
  B[Page, plain JavaScript] --> A[FastAPI]
  M[Mail and quotes] --> R[reading.py: model form and word checks]
  R --> D[(SQLite, one copy per visitor)]
  A --> G[agent.py: read and propose]
  G --> D
  D --> U[rules.py and planner.py]
  U --> A
  A -->|yes with If-Match| D
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS, plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | SQLite with foreign keys |
| AI | Recorded Claude answers; optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, ruff, OR-Tools CP-SAT (tests only) |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/late-part-ship-date
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m lateship
```

Then open http://localhost:8080.

## For a technical reader

- **Tables:** `copies`, `shop`, `robots`, `plan`, `orders`, `quotes`, `proposals`, `decisions`.
- **One store:** the answer needs drawing version, quotes, robot state and test stand time together. A real ERP would feed `orders` and `quotes`, a shop floor system `robots` and `plan`. None is connected.
- **Safe to change alone:** a new reader produces the checked form, a new agent calls the three tools. The yes stays in `store.py`.

## Technical details

- **Planner:** two assembly benches (2 days a robot), one test stand (1 day a robot), Monday to Friday. A new maker's first piece adds 2 days.
- **Gateway:** if set, it receives the four messages at each search. If any answer fails the checks, all four recorded answers are used. The page names the source.
- **Privacy:** no sign-in and no typed text. A cookie holds a random id. Data is made up, kept in a temporary file and cleared at restart, so no real person's data is held.
- **Limits:** the newest 300 visitor copies are kept. Nothing is sent to any supplier or customer.
- **Assumptions:** the late purchase order can be cancelled free. Quotes are for all five sets.
- **Left out:** splitting an order between makers (neither program tries it) and a second order.
- **Main choice:** a small planner of our own. A solver in the image was not used: the robots are alike, so serving them in arrival order is enough.
- **At ten times the size:** several orders share benches and stand, so the planner needs a solver, and the store a database server.
