# Which customer account needs you, and did their agent get better

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-eval-account-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

Someone who looks after customers of an AI product has to know which account is slipping, and
what to show that customer at the next review. This app ranks accounts by risk, tests each
customer's agent answers before and after a prompt change, and drafts the review.

**Live demo: [agent-eval-account-desk-demo.tanglement.dev](https://agent-eval-account-desk-demo.tanglement.dev)**

All customers, teams and agent answers are invented. No model runs: the answers are stored with the sample data.

![An account's risk signals, teams and evaluation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-eval-account-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, because visitors share it. Then press **Harbor Mutual Bank** at the top of the list. Its health signals appear, each with its risk points.
2. Press **Draft QBR**. The draft, a quarterly business review, says the evidence is missing.
3. Press **Run eval on production traces**. Under the current prompt, 2 of 6 sample traces pass, and each row says why.
4. Press **Compare with the new prompt**. The new prompt passes 6 of 6, and no trace that passed before fails.
5. Press **Draft QBR** again. It now shows the before and after counts, and the plan gains a step. **Reset sample data** starts over.

## What it does

The page is one screen with these parts.

- **Account list:** four accounts, highest risk first, with annual value, renewal date and the first failed signal, if any.
- **Account health:** five signals with points, weekly traces and evaluated traces, and which teams run evaluations.
- **Evaluate their agent:** one check per account. It tests grounding, the tool called, promises or response time.
- **QBR and account plan:** the goal, health, usage, evidence and next steps, filled from the data by fixed rules.

## Why it is built this way

- **The score shows its working.** Each signal carries its own points, and four show the SQL that produced their values. The renewal signal shows a short formula. The limit: the thresholds and points are fixed by hand.
- **The check is shown as code.** The page prints the Python function that judged the traces. Named values it reads are not part of that printout.
- **Before and after use the same questions.** The two prompts are scored by one function on matching cases, and a case that newly fails is listed. The answers are stored samples, so this shows the method, not a real prompt.
- **The review asks for proof first.** Until a comparison has run for an account, the draft says the evidence is missing. It does not require the new prompt to be better.
- **The checks are narrow on purpose.** Grounding compares words and digits. Adding "not" to a long sentence copied from the text still passes, so a person still reads the answers.

![Before and after results for one account's traces](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-eval-account-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[(SQLite in memory)]
  A --> E[Python checks on stored traces]
  E --> D
  D --> Q[QBR draft]
  Q --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with its own script |
| App | Python 3.11 or newer, FastAPI, Uvicorn |
| Data | SQLite in memory, filled at start |
| Checks | Plain Python functions |
| Tests | pytest, with ruff for lint |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
uvicorn evaldesk.api:app --port 8000   # http://localhost:8000
```

## Technical details

- **Privacy:** there are no accounts to sign in to. Visitors share one set of data, so a comparison run by one person shows up in the draft for the next.
- **Data:** it lives in memory. A restart or **Reset sample data** puts it back. Dates are counted from a fixed day, 2026-03-02, so the signals stay the same.
- **Risk bands:** 60 points or more is At risk, 30 or more is Watch, and below that is Healthy.
- **Grounding:** an answer fails when a word made only of digits is not in the retrieved text, or when under 60% of its counted words are.
- **Tests:** run `pytest` after the install.
- **Not included:** a real agent, real traces, sign-in, and sending the review anywhere.
