# Enterprise AI Roadmap Office

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://enterprise-ai-roadmap-office-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

In many companies each department runs its own AI pilots and buys its own tools. This board puts
them into one company roadmap: which pilots are ready, which are blocked and on what, what fits
the budget, which tools overlap, and who needs training first.

**Live demo: [enterprise-ai-roadmap-office-demo.tanglement.ai](https://enterprise-ai-roadmap-office-demo.tanglement.ai)**

The company, pilots, tools and figures are invented.

![The approval gates and the next step for each pilot](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enterprise-ai-roadmap-office/docs/main.webp)

## Try it

1. Read **Approval gates and next step per pilot**. Three of the seven pilots read "Needs data", and each row names what is missing.
2. Under **Prioritized roadmap**, press **Fix the gaps for Renewal risk summaries**. The committed sum goes from $200k to $410k.
3. Type 300 in **Budget (thousand $)** and press **Update**. The renewal pilot moves to the deferred list with the reason "Over the budget".
4. Scroll to **One toolset: cost and efficacy**. Three drafting assistants and two code assistants overlap. The most effective one in each group is kept, and the others are marked to retire or move.
5. Read **Enablement plan**. Support, Sales and Legal come first, because they have pilots or ideas and low AI skills.

## What it does

- **Company success metrics** counts the pilots, the measured results, the average progress to target, and the value in production.
- **Approval gates and next step per pilot** checks five gates and gives a next step, such as start a pilot, keep piloting, move to production, stop or scale.
- **Prioritized roadmap** fits pilots into a budget, marks each with a quarter, and gives a reason for each deferred one.
- **Governance: who must approve** lists the approvers for each pilot by risk tier.
- **One toolset: cost and efficacy** compares overlapping tools and shows a gross saving.
- **Enablement plan** ranks departments for training.

## Why it is built this way

- **Three gates block a pilot.** Without an owner, a success metric or classified data, a pilot stays off the roadmap. The other two gates only mark it "Conditional": it is planned after cleared pilots, and an idea is told to close the gaps first.
- **The next step follows a written rule.** A running pilot that passes the blocking gates is judged on progress to target, rounded to two decimals. From 80% it moves to production, and from 40% it continues. A badly chosen metric gives a bad answer.
- **The budget is filled in order.** Production, paused and stopped pilots take no part. Of the rest, those that cleared the gates go first, then the higher score. A pilot that does not fit is skipped and a cheaper one can take its place, so the plan can miss the best mix.
- **Tools are compared on results and cost.** The highest measured efficacy wins in each category, and lower cost breaks a tie. The saving is gross: it leaves out the price of the extra seats on the kept tool, and the page says so.

![The roadmap after a fix and a lower budget, with the deferred reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enterprise-ai-roadmap-office/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|board| A[FastAPI app]
  B -->|what-if| A
  D[Sample pilots, tools and skill levels] --> G[Gates and stage rules]
  G --> R[Roadmap within a budget]
  D --> T[Toolset rule]
  D --> E[Training order]
  D --> V[Approvers by risk tier]
  R --> A
  T --> A
  E --> A
  V --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inside and no build step |
| Data | Python constants, with no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn office.api:app --port 8080
```

Then open http://localhost:8080. One test fails at the moment, as explained under Tests below.

## Technical details

- **No model:** the sample figures are typed into `data.py`, and the rules in `engine.py` work out the verdicts from them. The server makes no outside calls, but its `/docs` page loads public files.
- **What-if:** a fix is computed on a copy of the sample data and is not saved. It updates the gates and the roadmap, but not the governance table. Reload the page to undo it.
- **Risk tier:** three pilots are marked high risk by a fixed list in `data.py`. The tier is not worked out from a pilot's data.
- **Limits:** the button fixes one pilot, and `POST /api/what-if` takes the others. A quarter holds three pilots, and with this sample data the plan in the app stays within the first quarter.
- **Tests:** gates, next steps, budget, what-if, the API, approvers and the tool rule. One of the seven fails: it expects a drafting tool with 64% efficacy to move at renewal, while the rule retires an overlapping tool below 65%.
- **Privacy:** no sign-in, and the app code stores nothing about a visit. The server log prints addresses.
- **Not included:** editing, saved plans and links to other systems.
