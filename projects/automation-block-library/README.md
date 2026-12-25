# Let teams build their own request workflows, safely

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://automation-block-library-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Sales, marketing and finance staff ask the same questions again and again, and one engineer
cannot automate them all. Here each team builds its own workflow from ready-made blocks, and it
goes live only after the team's test cases pass.

**Live demo: [automation-block-library-demo.tanglement.dev](https://automation-block-library-demo.tanglement.dev)**

All policies, limits and requests are invented. Visitors share the same demo state.

![The workflow builder with a request and the health figures](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/automation-block-library/docs/main.webp)

## Try it

1. Press **Reset sample data**, stay on the Sales tab and press **Run tests**. 3 of 4 checks pass: the workflow would answer a 30 percent discount on its own.
2. Press **Publish**. It is refused.
3. Add **Check the limit**, then **Hold for a person**, with the buttons under the list. Press **↑** once on **Check the limit**, then once on **Hold for a person**. Press **Publish** again: version 1 is live.
4. Press **Send request**. The 25 percent discount in the box is held for approval and no reply is written.
5. Tick **Simulate a policy search outage** and press **Send request** again. The request is marked failed and an alert shows availability below 99.9%.

## What it does

| Part | What it does |
|---|---|
| Build the workflow | Add, remove and reorder blocks, run the team's tests, publish |
| Send a request | Runs the published workflow and shows each step and the reply |
| Is it healthy? | Counts of requests and of answered, held, failed and model-drafted ones, an alert and recent requests |

## How the AI is kept honest

- **Limits and holds are plain code.** For a request that matches a policy, Sales is checked for a number followed by `%` or "percent", and Marketing and Finance for a number after a dollar sign. Limit: other spellings are misread; "30 pct", "$12k" and "1,000%" are not held.
- **The model only words a reply.** With commas taken out, a draft with a group of digits that is not in the policy, its id or the request is replaced by the policy text. Limit: known digits can be recombined, and numbers in words and wrong meaning pass.
- **Publishing checks the draft again.** When **Publish** is pressed, the server checks the block order and, if that passes, runs the team's test requests. Editing a draft leaves the live version alone. Limit: the tests are a short fixed list for each team.
- **A failed search gets no reply.** The request is counted as failed. Limit: no queue or person is told, and the failure here is a switch that simulates an outage.

![A held request and the outage alert](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/automation-block-library/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> L[Workflow library]
  L --> T[Test cases]
  L --> S[Keyword policy search]
  L --> C[Limit check]
  L -->|reply wording| M[Model gateway, optional]
```

The blocks are Find the policy, Check the limit, Hold for a person, Draft the reply and Tell the team. Publishing also refuses a wrong order, such as a reply drafted before the policy is found. Marketing and Finance start with a published workflow and Sales starts without one.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | one static HTML file with an inline script |
| Model | optional chat-completions gateway, set by `LLM_GATEWAY_URL` |
| Infrastructure | Terraform file that runs the container on a Docker host with a health check |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/automation-block-library
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn blocklib.api:app --port 8000
```

Without `LLM_GATEWAY_URL` the reply quotes the policy text.

## Technical details

- **Privacy:** there is no sign-in, and recent requests are shown to all visitors. With a gateway set, a request that reaches **Draft the reply** is sent to it with the matching policy.
- **Policy search:** shared words between the request and policies of the same team, with title words counted more. It is not embeddings or a vector database.
- **Health figures:** they cover up to the last 500 requests since the last restart or reset. The target is 99.9% availability.
- **Limits:** state is held in memory.
- **API:** the pages under `/docs` list the JSON endpoints.
- **Not included:** no connection to a customer, marketing or finance system, no saved history and no approval inbox, so a held request waits and nobody is asked.
