# Security guardrails for student records on AWS

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A school technology team must keep student records safe while its cloud setup keeps changing.
This app checks a model of that setup against seven rules, tests each possible fix, and waits
for a person to approve one.

This project has no live demo at present. Run it on your own computer with the commands below.
The setup, names and numbers are invented, and each change is simulated. No cloud account is used.

![The findings dashboard with severities, owners and days to fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/student-data-aws-guardrails/docs/main.webp)

## Try it

1. Press **Analyze**. Seven findings appear (3 critical, 3 high, 1 medium), each with an owner and a number of days to fix it, and a drift report lists five changes.
2. Press **Open** on the first finding, the open SSH rule. Three fixes are tested and one is recommended. Press **Show diff** to see the change.
3. Press **Approve** on the option that removes every admin rule. The gate refuses it. Then press **Approve** on the recommended one with the name box empty, which is also refused.
4. Type a name and press **Approve** again. The finding clears in the simulation and an audit entry appears.
5. Open **2. Bring up an environment** and run the three scenarios. One is promoted, one is blocked before apply and one is rolled back.

## Screens

| Screen | What it does |
|---|---|
| 1. Review the estate | Findings, drift report, tested fix options, a pull request draft and approval |
| 2. Bring up an environment | Three pipeline runs, stage by stage |
| 3. Policy tests | The rules against states that must trip them and states that must not |
| Eval | Scores against a stored answer key |

## How the AI is kept honest

- **Code decides and the model only rewords.** Rules, drift, fix options and ranking are plain functions. The optional note from a model is dropped if it holds a run of digits not found in the facts or words such as "has been". The limit: numbers written as words and other wordings of a claim can pass.
- **Each fix option is tested before it is offered.** It is applied to a copy of the setup and the rules run again. The limit: which options disrupt every district, and how many services, is written by hand in the code.
- **A blocked option cannot be approved.** The gate allows at most 50 districts disrupted, one service touched and a change that can be undone. The limit: the approver name is typed text and nobody is signed in.
- **Approvals and rejections are chained by hash.** Each entry includes the hash of the one before. The limit: refused attempts are not logged and the log is held in memory.
- **The pipeline checks the first group after apply.** One run has a setting that shows up only once deployed. The check on the first group of districts finds it and rolls back. The limit: this is a scripted simulation.

![The rolled back pipeline run, stage by stage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/student-data-aws-guardrails/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Module versions build the setup] --> S[Declared and deployed state]
  S --> R[Seven rules]
  R --> O[Fix options and gate]
  O --> P[Named approval] --> L[(Audit log in memory)]
  G --> Q[Pipeline runs] --> R
  B[Browser page] --> A[FastAPI] --> R
  A --> M[Optional model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI |
| Screen | One static HTML page |
| Setup model | Python dictionaries shown as configuration text |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, with an eval run as a module |

## Run it

Needs Python 3.11 or newer. Run these from this folder.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/python -m secbase.evaluate
.venv/bin/uvicorn secbase.api:app --port 8060   # http://127.0.0.1:8060
```

## Technical details

- **Rules:** admin ports open beyond the VPN or other ports open to the world, a student database that is public, unencrypted or short of backups, a district role that reads the whole shared bucket, broad wildcard permissions, a student bucket missing controls, a student data assistant missing controls and an audit trail with gaps.
- **Policy tests:** 20 cases, including decoys such as a public load balancer on port 443.
- **Eval:** seven seeded problems and six decoys. The answer key was written beside the rules, so the scores show a regression gate and say nothing about real infrastructure. It rewrites `eval-report.md`.
- **Model:** without `LLM_GATEWAY_URL`, **Explain with model** shows the built-in text. Tests and the eval call no model.
- **Sessions:** changes are kept for each browser session id, for up to 300 ids in memory.
- **Not included:** a real Terraform provider, sign-in and stored state.
