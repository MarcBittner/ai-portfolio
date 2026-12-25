# AI practice delivery gate

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A consulting team that builds AI tools inside its clients' systems needs to know what is safe to
release. This app checks a list of deployments against the team's standards and waits for a person
to approve a fix.

This demo is not hosted; run it on your own machine. All companies and deployments are invented.

![Findings ranked by priority](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-practice-delivery-gate/docs/main.webp)

## Try it

1. Press **Analyze the sample**. Findings appear, ranked by a computed priority. Press **Explain** on a card. Without a model gateway its label says it is a template.
2. On the finding for the vendor-risk agent acting without oversight, press **Apply (simulated)**: it is refused. Type a name, press **Approve**, then **Apply (simulated)**. The finding disappears.
3. The same finding on the invoice-matching agent is blocked, because it works on finance data.
4. Open the **Eval** tab to see precision and recall for each rule.

## What it does

| Part | What it does |
|---|---|
| Findings | Each problem with its priority, proposed fix, approve, apply and reject |
| Data | The deployment rows that were checked |
| Audit | The approve, reject and apply actions, chained by hash |
| Eval | Rule results against hand-written answer keys |
| Bring your data | Paste your own list as JSON |

## How the AI is kept honest

- **Rules find the problems.** Six written rules decide what is wrong. The model only explains a finding. The limit: the rules trust the values in each row.
- **Apply needs an approval first.** A fix that was not approved is refused. The limit: the approver name is not verified, and changes are simulated.
- **One change is blocked here.** An autonomy change on a deployment that touches finance data cannot be approved in this app. The limit: the other fixes on finance deployments can, and the block assumes each row has its own name.
- **Model text gets a simple check.** A reply with a run of digits that is not in the facts is replaced by a template. The limit: words and meaning are not checked.

![The audit log after an approval and an apply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-practice-delivery-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Six rules]
  A --> S[Session: approvals, apply, audit]
  A -.explanations.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Data | Sample rows in code; sessions in memory |
| Model | Optional chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
pytest -q
python -m practicegate.evaluate
uvicorn practicegate.api:app --port 8030
```

The eval command rewrites `eval-report.md` in that folder.

## Technical details

- **Input:** a list of deployment rows. The Data tab shows their columns.
- **Priority:** severity times ten, plus one for each missing control on an access or audit finding.
- **Fix check:** before a fix is applied, the changed list is run through the rules again. It must clear the finding without creating a new one.
- **Limits:** the app turns away a list over 500 rows and keeps at most 200 sessions.
- **Model:** the request carries no key and no model name. Without a gateway a template is used and labelled.
- **Not included:** reading real client environments, sign-in and saved data.
