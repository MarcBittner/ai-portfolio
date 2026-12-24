# Practice Signing Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://practice-signing-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A consulting practice sells the same few architects to every client. Sign the biggest proposal and
three smaller ones may no longer fit. This desk tells the head of the practice which proposals to
sign, when each should start, and what to do when signed work no longer fits.

**Live demo: [practice-signing-desk-demo.tanglement.dev](https://practice-signing-desk-demo.tanglement.dev)**

The practice, its clients and its numbers are invented.

![Advice to sign four of seven proposals, without the biggest one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/practice-signing-desk/docs/screenshot.png)

## Try it

1. The desk says to sign 4 of 7 proposals. They bring $989,800. Under **If you sign it anyway**, see that signing the biggest one, Omnichannel replatform, would bring $299,800 less.
2. Press "One solution architect joins". The advice changes: with one more architect the biggest proposal belongs in the plan. Press **Undo the last change**.
3. Press **Sign these** 4, then "Marketplace launch ends 4 weeks later". The signed work no longer fits: architects are 20 hours a week short from week 8 to 10.
4. Three ways out appear with their price. Press **Use this repair** next to the first one. It moves one start to week 11, which is 3 weeks later than the client agreed.
5. Open **Your numbers**, change a fee or press **Add a proposal**. The desk works the plan out again. **Start again with the sample** brings the first screen back.

## What it does

| Part | What it does |
|---|---|
| Proposal by proposal | Sign, hold or ask for more, with the reason and the price of doing it anyway |
| Hours still free in each week | Shows the weeks where a role is sold out, for 26 weeks |
| What would one more person bring? | Compares the gain from one hire in each role with the cost |
| Note to the sales lead | Puts the decisions into a short note |
| Your numbers | Takes your own people, projects, proposals and margin floor |

## How the AI is kept honest

- **The plan is computed, not written.** `planner.py` searches the combinations of proposals and start weeks. No model takes part. A very large search stops early. The screen then says that the plan is not a proven best, and it compares nothing with it.
- **The model only words the note.** Code refuses it when a proposal is missing or on the wrong side, when a start week is wrong, or when a number is not in the plan. It does not notice a wrong reason, or a number from the plan in the wrong place.
- **Without a model the note still comes.** A fixed form is used, and the screen says which of the two you read.

![Signed work that no longer fits, with three repairs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/practice-signing-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser keeps the practice] -->|all numbers| A[FastAPI]
  A --> V[practice.py: checks the numbers]
  V --> P[planner.py: search with NumPy]
  P --> D[advice.py: reasons and prices]
  D --> B
  D --> N[note.py: note and its check]
  N -->|optional| M[Model address]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Search | Branch and bound, written here with NumPy |
| Screen | One HTML page and one JavaScript file, no build step |
| Model | An address that speaks the OpenAI chat format, optional |
| Tests | pytest |

## Run it

Needs Python 3.11.

```bash
cd projects/practice-signing-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn signdesk.main:app --port 8080
```

To let a model word the note, set `LLM_GATEWAY_URL` before the last command. `LLM_API_KEY` and `LLM_MODEL` are optional.

## Technical details

- **What is compared:** fees minus contractor cost over 26 weeks. Own salaries are left out, because they are paid whichever deals are signed. The margin floor uses the full cost of own hours.
- **Hours:** running projects take theirs first. A proposal spreads its hours evenly over its weeks. Contractors fill a gap up to the weekly hours you enter.
- **Repairs:** later starts with the fewest weeks beyond what a client agreed, more contractor hours, or releasing one client. Each price is the change against the plan as it was signed, and the cheapest comes first. A lost relationship has no price here.
- **State:** the server keeps nothing between requests, so a restart loses nothing and visitors do not see each other. Each browser tab holds its own numbers.
- **Limits:** 9 proposals, 12 running projects and 6 roles. All proposals are taken as ready to sign; the chance of winning is not modelled. A large search for later starts also stops early, and may miss a gentler move.
- **Tests:** small practices worked out by hand, and 25 random ones where the search must agree with trying each combination.
- **Not included:** holidays, single people with their own skills, payment dates, and a link to a sales or time system.
