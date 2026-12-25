# A rollout planner for replacing shared passwords and keys

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://infrastructure-identity-rollout-assistant.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/framework-FastAPI-009688)

Moving a company from shared passwords and long-lived keys to short-lived sign-in certificates goes wrong when the setup is mistaken, and people are locked out or keep access too long. This app turns a list of what a customer runs into a phased plan and a configuration, tests it against example logins, and names what is broken in an existing one.

**Live demo: [infrastructure-identity-rollout-assistant.demo.tanglement.ai](https://infrastructure-identity-rollout-assistant.demo.tanglement.ai)**

All customers are invented.

![The plan for a new rollout with its risks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infrastructure-identity-rollout-assistant/docs/main.webp)

## Try it

1. The page opens with **Greenfield rollout** and its plan: six phases with owners, and risks that each name their source.
2. Press **Generate**. You see the configuration, 12 example access checks replayed against it, and a line that says it is ready.
3. Press **Everyone is denied**, then open **3. Deployed config and diagnosis**. It shows that the login connector reads the wrong claim, the failing examples, and a proposed change with the result after it.
4. Press **Healthy deployment** and click the same tab again. It says no action is needed.

## Screens

| Tab | What it does |
|---|---|
| 1. Plan | The customer inventory beside the phases and risks. |
| 2. Configuration | The generated roles, login mappings, agents and machine identities, with the example logins and an audit trail. |
| 3. Deployed config and diagnosis | Causes, evidence, a fix and the difference it makes. |
| Bring your inventory | A box to paste your own inventory in the same shape. |
| Eval | Scores the diagnosis on six invented customers against stored answers. |

## How the AI is kept honest

- **The model explains, code decides.** The plan, configuration, checks and diagnosis are plain code. A model reply with ordinary digits that are not in the facts is replaced by a template. The limit: number words and the text around numbers are not checked.
- **Ready depends on the checks and the example logins.** The generated configuration is marked ready when the static checks find nothing and each example gives the expected result. The limit: an inventory with no examples is marked ready on the static checks alone.
- **A fix is re-checked before it is marked verified.** The patched configuration must lose that cause and gain no new cause or failing example. The limit: it is a test on the examples given, told apart by their ids, and the app does not apply it anywhere.
- **In a deployed configuration, an unexplained failure is reported, not guessed.** It is listed as `UNEXPLAINED` with no fix. The limit: an example is linked to a fault by the type of failure, so a link can be wrong.

![A diagnosis with its evidence and proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infrastructure-identity-rollout-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  I[Inventory in YAML] --> A
  A --> P[Plan and risks]
  A --> G[Generated configuration]
  G --> V[Checks and example logins]
  D[Deployed configuration] --> V
  V --> X[Diagnosis and fix]
  M[Model, optional] --> E[Explanation check]
  X --> E
  P --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn, PyYAML |
| Page | One HTML file with its own script |
| AI | A model behind a chat completions endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
python -m ruff check src tests && pytest -q
python -m idrollout.evaluate
uvicorn idrollout.api:app --port 8080
```

Open port 8080. The eval rewrites `eval-report.md`. Without `LLM_GATEWAY_URL` the explanations are templates.

## Technical details

- **Input:** one YAML document with a customer name, identity provider, resources and teams. Cloud, policy, machines, notes, examples and a deployed configuration are optional. It is capped at 200,000 characters, and a large request can be refused below that.
- **Plan:** risks come from rules over the inventory and from keywords in the notes, such as audits and change freezes.
- **Configuration:** one role per team, with a certificate lifetime of 8 hours or a lower policy maximum in whole hours, and a second factor on roles that reach production. Machine identities get one-hour certificates.
- **Checks:** static checks for ten causes, then the examples are replayed through a small model of access. No real identity provider or host is contacted.
- **Grounding:** replies over 600 characters are also replaced.
- **What a model receives:** the computed facts for the plan or one cause with fixed instructions, and your address from a forwarding header or the connection.
- **State:** the server saves nothing between requests.
- **Eval:** the answers were written with the customers, so it guards against regressions.
