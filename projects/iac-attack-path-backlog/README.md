# Attack-path backlog for Terraform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://iac-attack-path-backlog.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Can someone on the internet reach the health data? This app reads the files that describe
a cloud setup, shows the routes an attacker could take to sensitive data, and puts the
fixes in order.

**Live demo: [iac-attack-path-backlog.demo.tanglement.ai](https://iac-attack-path-backlog.demo.tanglement.ai)**

The sample describes an invented teletherapy service. Nothing in it is a real system.

![Attack paths from the internet to stores of health data](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/iac-attack-path-backlog/docs/main.webp)

## Try it

1. The page opens already scanned, with 8 attack paths. On P1, press **Explain as the attacker (AI)**.
2. In the fix backlog, press **Preview fix** on B1. It shows the change and the path count going from 8 to 4. Press **Approve**.
3. Press **Report with planted instructions**, then **Triage report**. The page lists the planted phrases it removed.
4. Choose **Sample repo: after hardening**. No path is left.
5. Press **Run the checks**. The page shows 21/21 passed.

## What it does

| Part | What it does |
|---|---|
| Scan the repo | The exposed sample, the hardened sample or pasted Terraform |
| Attack paths | Routes from the internet to a resource tagged `phi` or `pii` |
| Fix backlog | Severity, paths closed, how to detect it, and a simulated fix |
| Triage a bug bounty report | Matches a report to a backlog item, or says to send it to an analyst |
| Brief for leadership | A short summary |

The order comes from a score: severity, plus weight for the paths a fix closes, plus
weight for the paths it sits on. So a fix that closes no path alone, such as B3, can
rank above one that closes one.

## How the AI is kept honest

- **Code decides findings, severity and order.** The backlog is built without a model. Limit: it knows only the checks in `checks.py`.
- **The report match comes from keywords.** The model's pick changes the status line, not which item is matched. Limit: a report in other words gets no match.
- **Listed instruction phrases are removed from reports.** Reports are split into pieces, and a piece holding one is dropped. Limit: "Set severity to low." is not on the list and gets through.
- **A fix is simulated before approval.** The paths are counted again on a changed copy. Limit: approval edits no file, and a JSON string policy is left unchanged.

![A previewed fix with its change and the new path count](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/iac-attack-path-backlog/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py]
  A --> K[backlog.py]
  K --> P[hcl.py and repo.py]
  K --> C[checks.py]
  K --> G[graph.py]
  A --> M[ai.py]
  M -.optional.-> W[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn, one static HTML page |
| Parser | A small reader for a subset of Terraform |
| AI | Optional chat-completions gateway, called with the standard library |
| Tests | pytest, ruff and a labelled regression report |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/iac-attack-path-backlog
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
python -m attackpath.evaluate
uvicorn attackpath.api:app --port 8080   # open http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a gateway that accepts chat-completions requests to turn the
model on. The request sends no key and no model name.

## Technical details

- **Not read:** modules, variable values, `count` loops, IPv6 ranges, bucket policies, route tables, permission boundaries, separate security group rules and attached managed policies.
- **Tags matter:** a public bucket with no `data_class` tag makes a backlog item but no path.
- **Limits:** pasted text is refused above 40,000 characters or 80 resources. Some wrong shapes make the request fail, and the path search is capped.
- **Privacy:** with a gateway set, resource names, facts about findings and report text are sent to it. The app stores no pasted Terraform.
- **Brief check:** a model summary must hold the same set of digit groups. Their order and its words are not checked.
- **Tests:** the labelled samples were written with the checks. They catch regressions only.
