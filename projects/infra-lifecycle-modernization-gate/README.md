# A rule gate for AI-drafted infrastructure plans

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://infra-lifecycle-modernization-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/framework-FastAPI-009688)

A team that retires old servers or upgrades them can skip a step when in a hurry, and lose data or break a service. This app lets an AI draft the plan, checks it step by step against written rules, and asks a named person to approve it.

**Live demo: [infra-lifecycle-modernization-gate-demo.tanglement.dev](https://infra-lifecycle-modernization-gate-demo.tanglement.dev)**

All situations are invented and all systems are simulated.

![The page with a plan checked by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infra-lifecycle-modernization-gate/docs/main.webp)

## Try it

1. Open the page. The first situation, **Move a legacy app off aging hosts**, is already chosen. Its story, a note from the ticket and its goal are shown.
2. Press **Load the tempting plan**. It powers off the old hosts at once, and the gate refuses it under the rule "decommission-checklist".
3. Press **Ask the AI for a plan**. The page shows each model attempt, then says where the plan below came from. Without a model it says so and fills in a plan found by search, which the gate allows.
4. Type a name in the box marked **your name** and press **Approve and apply**. You see the number of steps applied, whether the goal was reached, and a short audit code.

## What it does

| Part | What it does |
|---|---|
| Situations | Four to pick from: the legacy app, an old operating system, three overlapping clusters, and hardware past vendor support. |
| Plan box | Holds one action id per line. Type in it, or click an action button to add a line. |
| Gate table | Shows each step as allowed or refused, with the reason. It stops at the first refusal, and checks at most ten lines. |
| Approval | Takes a name and runs the gate again before applying. |
| Eval table | For each situation: the length of the safe plan, whether it reaches the goal, and what stops the tempting plan. |

## How the AI is kept honest

- **The model picks from a fixed list of actions.** The code pulls known action ids out of the reply, up to eight, and drops the other words. The limit: it does not read meaning, so "do not power-off-old-hosts-now" counts as choosing that action.
- **A model plan is used only if it passes the gate and reaches the goal.** After a refused or unfinished plan it gets one more try, with the last plan and a reason. If that fails too, or no model is set, a search over the same rules supplies the plan, and the page labels it. The limit: some malformed model replies fail the request instead.
- **Approval runs the gate again.** A plan with a refused step in its first ten lines is turned down, and so is an empty name. The limit: the name is not verified, and a safe plan that stops short of the goal can be applied.
- **Each tempting plan is stopped at the start of its own situation.** Its action is banned while a starting fact holds. The limit: in another situation the same action can pass, for example powering off old hosts in the operating system case.

![The tempting plan refused by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infra-lifecycle-modernization-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Planner]
  P <--> M[Model, optional]
  P --> G[Gate: typed rules]
  P --> S[Search for a safe plan]
  S --> G
  B --> G
  G --> L[Audit list in memory]
```

The arrow into the audit list is used only on approval.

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
PYTHONPATH=src python -m ilmg.evaluate
PYTHONPATH=src uvicorn ilmg.api:app --port 8080
```

Open port 8080. Without `LLM_GATEWAY_URL` the plan comes from the search.

## Technical details

- **Rules:** an action may name facts it needs, facts that ban it, and facts it adds or removes. The gate replays the plan from the starting facts.
- **Step limit:** the gate checks the first ten lines. The app accepts up to twelve, and writes the unchecked ones into the audit entry too.
- **Audit:** each entry carries the code of the one before, and the first says "genesis". The list sits in memory, is shared by all visitors, keeps the last 200, and is lost on restart. No code verifies the chain.
- **Eval:** `python -m ilmg.evaluate` fails if a safe plan misses its goal or a tempting plan passes. It does not test a model.
- **What the model receives:** the story, the facts, the goal, the list of actions, the ticket note where there is one, and fixed instructions on how to answer. A second try adds the last plan and a reason. Your address goes with each call in a header.
- **Not included:** real infrastructure, costs in money, logins or a database.
