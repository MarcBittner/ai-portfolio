# A quarterly review desk for an infrastructure team

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://infra-operating-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/framework-FastAPI-009688)

A team lead has to turn a quarter of outages and looming limits into a plan that fits the people available. This app has a model read the incident writeups, then code ranks the work, fills the engineer-weeks and holds back approval while key gaps are open.

**Live demo: [infra-operating-review-desk.demo.tanglement.ai](https://infra-operating-review-desk.demo.tanglement.ai)**

The platform, the incidents and the people in it are invented.

![The roadmap for the quarter](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infra-operating-review-desk/docs/main.webp)

## Try it

1. Open the page. The top box lists five risks, with the critical ones in red. Below it are eight incidents.
2. Press **Read incidents with the model**. Each writeup is read by the model and by keyword rules. Without a model, the message says rules only and one incident is left for you.
3. In the cause list for I8, pick "detection", and pick a cause for any other incident left open. The roadmap updates.
4. Move the **Engineer-weeks available** slider to 10. A critical risk is listed as not funded. Move it back to 30.
5. Press **Approve the plan**. It is refused, because one funded item has no owner. Type a name of three characters or more in the box above the button and press it again. The page shows the plan as a YAML file.

## What it does

| Part | What it does |
|---|---|
| What cannot wait | Capacity limits and recovery drills, with the critical ones in red. |
| Read the incidents | The writeups, a cause list for each, and how that cause was reached. |
| Roadmap for the quarter | The slider, the work marked funded or deferred, and a table by domain. An explain button asks the model about one item. |
| Approve | Boxes for owners and risk acceptances, and the approve button. |
| On-call and ownership | Page load per engineer, and domains with no owner or one person. |
| Check the fallback reader | Scores the keyword rules on labelled writeups. |

## How the AI is kept honest

- **The model alone does not set a cause.** Its label counts when the keyword rules give the same one. If they differ, a person picks. If the model gives no usable label, the rules decide where they can. The limit: the two can agree and both be wrong.
- **Funding is arithmetic on the causes.** The causes decide each item's incidents, and plain functions rank and fund the work. The limit: the ranking is a simple rule, and fewer weeks can fund an item that more weeks defer.
- **A model explanation is checked before it is marked accepted.** The check looks for ids outside the facts, missing evidence where the item has incidents or critical risks, new figures, and any owner's name. The limit: it is a rough text match that some wrong text passes, and a rejected text is still shown.
- **Approval waits for open gaps.** Each incident needs a cause, each unfunded critical risk a written acceptance of 15 characters or more, and each funded item an owner of 3 characters or more. The limit: any words of that length count.

![A refused approval listing what is missing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infra-operating-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> K[Keyword rules]
  A --> M[Model, optional]
  K --> R[Agree or ask a person]
  M --> R
  R --> B
  A --> P[Roadmap and approval]
  P --> B
  A --> C[Explanation check]
  M --> C
```

The page holds the causes and sends them to build the roadmap. A successful new read replaces your picks.

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| AI | A model behind a chat completions endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
python -m ruff check src tests && pytest -q
uvicorn iord.api:app --port 8080
```

Open port 8080. Without `LLM_GATEWAY_URL` the keyword rules read the incidents.

## Technical details

- **Capacity:** weeks to full is the room left divided by weekly growth, rounded down. It is critical when that is no more than the lead time plus 2 weeks. A recovery drill is critical when it missed its target or was never run.
- **Ranking:** value is incident minutes, plus 60 for each critical risk closed, plus 1 for each thousand dollars saved a month. Items that close a critical risk go first, then value per engineer-week rounded to one decimal. An item with some value is funded if it still fits.
- **On call:** flagged at 25 pages or more, or 10 or more at night, in 30 days.
- **Approval is not an access control:** the server takes the causes and acceptances the browser sends.
- **Privacy:** no database or login, and your choices are gone on reload. With a model set, the writeup or the item's facts and your address, from a forwarding header or the connection, are sent to it.
- **Tests:** the fallback score uses 14 labelled writeups written beside the rules, so it guards against regressions.
