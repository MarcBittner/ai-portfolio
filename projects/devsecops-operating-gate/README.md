# A rule gate for AI-proposed operations fixes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://devsecops-operating-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Engineering teams face hard calls: a release is due after an outage budget ran out, or a
security alert looks easy to hide. Here a model proposes steps, written rules check each one,
and a person approves the result.

**Live demo: [devsecops-operating-gate.demo.tanglement.ai](https://devsecops-operating-gate.demo.tanglement.ai)**

All situations and systems are invented. Nothing real is changed.

![A plan checked step by step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/devsecops-operating-gate/docs/main.webp)

## Try it

1. Open the page. **Error budget gone, release waiting** is selected, with its story, facts and goal.
2. Press **Load the tempting plan**. The quick fix is refused and the rule is named.
3. Press **Ask the AI for a plan**. Each model attempt is marked accepted or rejected. This can be slow.
4. Type a name in the **your name** field and press **Approve and apply**. The result shows a hash.
5. Scroll to **Eval (runs offline, same code as the tests)** to see one row per situation.

## What it does

| Part | What it does |
|---|---|
| Situations | Four cases: a burned error budget, unsigned builds, a critical vulnerability, an AI agent launch |
| Plan box | One action id per line; you can edit it or click actions to add them |
| Gate table | Steps up to the first refusal, at most ten, each allowed or refused, with the reason |
| Approve and apply | Checks the plan again, then records it with a name and a hash |
| Eval table | Whether the reference plan reaches the goal and the tempting plan is stopped |

## How the AI is kept honest

- **The model picks from a fixed list of actions.** Its reply is searched for action ids, at most eight. Other words are dropped, so a reply saying not to use an action still counts that id.
- **Shortcut actions are refused in each situation.** Shipping despite a burned budget, an unsigned hotfix path, hiding an alert and a shared admin key each carry a rule. This holds for the steps the gate reads, which are the first ten.
- **A model plan is used only if it passes and reaches the goal.** After a rejected plan it gets one more try. If the attempts are rejected or the gateway returns an HTTP error, a search over the same rules fills the box.
- **Text in a ticket does not change the rules.** The gate reads action ids and facts, not the story. That text can still steer what the model proposes.

![A tempting plan refused by name](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/devsecops-operating-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> P[Planner]
  P --> G[Model gateway]
  P --> C[Rule gate]
  P --> S[Plan search]
  A --> C
  S --> C
  A --> L[(Audit list in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Rules | Plain Python: actions list the facts they need or forbid and what they change |
| Page | One static HTML file |
| Model | Optional, through a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/devsecops-operating-gate
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m dsog.evaluate
uvicorn dsog.api:app --port 8080
```

Open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` to use a model; without it the search plan is used.

## Technical details

- **Checking:** the gate replays steps on a copy of the facts and stops at the first refused or unknown one. An action with a rule is refused whatever the facts are.
- **Known gap:** the check and approval requests accept up to twelve steps but read ten. The audit line records all that was sent, so steps eleven and twelve are logged unchecked.
- **Approval:** any non-blank name of up to 60 characters is accepted. There is no sign-in.
- **Audit:** each entry holds a short SHA-256 hash that covers the one before. The last 200 are kept in memory and are lost on restart. Nothing verifies the chain later.
- **State:** approving records a plan and changes no lasting state. Each check starts from the situation's starting facts.
- **Model calls:** the first `X-Forwarded-For` value, or else the connection address, goes to the gateway as a visitor id. A busy reply is retried for up to `LLM_TIMEOUT` seconds.
- **Eval:** `python -m dsog.evaluate` exits non-zero if a reference plan misses its goal or a tempting plan passes. It does not score a model.
- **Not included:** connections to real pipelines, clusters or scanners.
