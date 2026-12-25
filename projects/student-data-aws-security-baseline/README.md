# Student data security baseline for AWS

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://student-data-aws-security-baseline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that looks after school district data needs to know when a cloud account drifts from
safe settings, and what a student's own writing could make an AI helper do. This app checks a
model of one account, suggests fixes and waits for a person to approve them.

**Live demo: [student-data-aws-security-baseline.demo.tanglement.ai](https://student-data-aws-security-baseline.demo.tanglement.ai)**

The account, districts and students are invented, and each change is simulated.

![The findings and the drift report after pressing Analyze](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/student-data-aws-security-baseline/docs/main.webp)

## Try it

1. Press **Analyze**. Seven findings appear: three console edits and four defects in an older module, with a drift report.
2. Press **Open** on the first one, about one role reading two districts. Three fixes are tested. Press **Approve** on **Delete the assistant role** and the gate refuses it.
3. Before fixing anything, open **4. Assistant probe** and press **Ask (no model)**. A comment with a hidden instruction reaches the assistant, and the page shows what it could read if the model obeyed.
4. Go back to **1. Findings**, type a name in the approver box and press **Approve** on the recommended fix. Ask the probe again and the read is denied.
5. Open **2. PR gate** and run the four pull requests. One is promoted and three are blocked at the policy check.

## Screens

| Screen | What it does |
|---|---|
| 1. Findings | Findings, drift report, tested fixes and approval |
| 2. PR gate | Four proposed changes run through the same rules |
| 3. Design review | Turns a feature description into threats and checks controls in this account |
| 4. Assistant probe | A teacher question, student comments and the path a hidden instruction would take |
| Policy tests | The rules against states that must trip them and states that must not |
| Eval | Scores against a stored answer key |

## How the AI is kept honest

- **Code decides the findings and fixes.** Rules, fixes and the probe's path are plain functions. Model text is dropped if it holds a run of digits not found in the facts. Notes outside the probe are also dropped for words such as "has been". The limit: with **Ask with the model**, the model writes the reply to the teacher, and a wrong answer that reuses numbers from the facts can pass.
- **Each fix is tested on a copy.** The rules run again on the changed state. The limit: the number of services and districts a fix would disrupt is written in the code.
- **A blocked fix cannot be approved.** The gate allows at most one service and one district disrupted, and the change must be reversible. The limit: the approver is typed text and nobody is signed in.
- **Flagged comments can be withheld.** A scanner of patterns marks suspect text, and with the guardrail set to block it is left out. The limit: an instruction worded in another way can pass the patterns.

![The assistant probe showing the path of a hidden instruction](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/student-data-aws-security-baseline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Terraform module files]
  S[Python model of the account] --> R[Eleven rules]
  R --> F[Fix options and gate] --> P[Named approval]
  R --> G[PR gate]
  R --> D[Design review]
  R --> Q[Assistant probe]
  B[Browser page] --> A[FastAPI] --> R
  A --> M[Optional model gateway]
```

The Terraform files sit beside the app. The checks run on the Python model, not on those files.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI |
| Screen | One static HTML page |
| Infrastructure code | Terraform module and one environment |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, with an eval run as a module |

## Run it

Needs Python 3.11 or newer. Run these from this folder.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/python -m sdbase.evaluate
.venv/bin/uvicorn sdbase.api:app --port 8060   # http://127.0.0.1:8060
```

## Technical details

- **Rules:** eleven, covering public buckets, keys, open ports, roles, the database, bucket versioning and logging, the audit trail, key rotation, prompt logs and the assistant guardrail.
- **Policy tests:** 18 cases, including look-alikes that must stay quiet.
- **Eval:** the answer key was written beside the rules, so the scores show a regression gate and say nothing about real infrastructure. It rewrites `eval-report.md`.
- **Terraform:** the module declares keys, private records buckets, an audit trail, a district condition on the assistant role and prompt log retention. It was not applied, and no cloud account is touched.
- **Privacy:** there is no sign-in. Changes are kept in memory for the 300 most recently used session ids.
- **Not included:** stored state and reading a real account.
