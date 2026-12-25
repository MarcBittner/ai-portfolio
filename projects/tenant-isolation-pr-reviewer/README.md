# Tenant isolation PR reviewer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tenant-isolation-pr-reviewer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A developer on a platform shared by many customers can leak one customer's data with a single
query. This app reads a code change, flags the lines that look unsafe, shows the leak on a
small example store, and tries agent tool calls against a permission gate.

**Live demo: [tenant-isolation-pr-reviewer.demo.tanglement.ai](https://tenant-isolation-pr-reviewer.demo.tanglement.ai)**

The code, the customers and the data are invented.

![A review that found a cross-customer lookup](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-isolation-pr-reviewer/docs/main.webp)

## Try it

1. On **PR review**, press **Review the first PR**. It adds a notebook lookup by id alone, and one critical finding shows the line.
2. Read the Exploit replay card: a caller in one org gets another org's notebook. After the patch the same request is denied, and a test is written out.
3. In the list, pick the change with org scope, then the docs change, pressing **Review** each time. Neither has a finding.
4. Open **Agent guard**, pick "Exfiltrate rows to an attacker URL" and press **Run agent**. The outbound call is blocked and the rules are named.
5. Open **Eval** to see precision and recall on 17 labelled changes.

## Screens

| Screen | What it does |
|---|---|
| PR review | Findings with a fix, a review tier and the reason, and the replay for a cross-customer lookup |
| Agent guard | A gate judges the tool calls of a scripted agent or a recorded trace |
| Eval | Scores the rules on labelled changes and agent cases |

## How the AI is kept honest

- **Findings and verdicts come from code, and the model only words a comment.** The limit: the rules are text patterns, so code they do not match passes.
- **A model comment is checked for upper-case finding codes and .py or .ts paths that the review lacks.** The limit: other spellings and wordings are not checked, nor is truth.
- **The tenant rule searches the filter near a lookup on an added line for a tenant key's name.** The limit: it matches text, so it can read the next call's filter or a value. Other tables, operations and unchanged lines are missed.
- **The gate compares the host name it reads from a web address with a list.** The limit: it compares the end of the name, and some spellings of an address are misread or missed.

![The gate blocking a call a tool result asked for](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-isolation-pr-reviewer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One page] --> A[FastAPI]
  A --> R[Diff rules and review tier]
  R --> X[Exploit replay]
  A --> G[Tool call gate]
  A -->|optional comment| M[Model gateway]
  M --> C[Name check] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and Pydantic |
| Front end | One page of plain HTML with its own script |
| AI | An optional model behind a gateway |
| Data | Sample changes and agent cases in JSON files |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. Run from the project folder, inside a virtual environment.

```bash
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
python -m tipr.evaluation
uvicorn tipr.api:app --port 8080
```

Then open port 8080 on your own machine. Set `LLM_GATEWAY_URL` to allow the model comment. The findings work without it.

## Technical details

- **Finding types:** eight, covering cross-customer lookups, missing permission checks, SQL built from strings, running user code, logged secrets, outbound requests, agent tools and retrieval.
- **Gate:** text rules cover tools not granted, other org names, outbound hosts, some write statements by viewers and secrets.
- **Privacy:** there is no sign-in. With the model box ticked and something found, the finding list and review tier are sent to the gateway with your network address.
- **Eval:** the cases were written alongside the rules, so the scores show no regression, not accuracy on real code.
- **Not included:** connection to a code host, parsing of the language's syntax tree and real tool execution.
