# Install preflight for a customer's own AWS account

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://byoc-install-preflight.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Software teams that install their product inside a customer's cloud account often find the
blockers halfway through. This app reads a description of the account first, lists what would
stop the install, labels each problem as a customer action or an install config change, and
proposes narrow fixes.

**Live demo: [byoc-install-preflight.demo.tanglement.ai](https://byoc-install-preflight.demo.tanglement.ai)**

All accounts, names and settings in the demo are invented.

![The preflight report for a bank account where eight of nine checks fail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/byoc-install-preflight/docs/main.webp)

## Try it

1. The page opens on **Regulated bank, first install**. Eight of nine checks fail. Each problem shows its evidence, whether it is a customer action or an install config change, and a fix.
2. Open **Requests to the customer**. Type a name in **approving engineer**, tick **I reviewed the evidence and the narrow asks**, and press **Approve and draft requests**. Five requests are drafted, not sent, with an audit log below them.
3. Open **What the agent did** to see the simulated read-only credential and one log line per check.
4. Go back to **Preflight report** and press **Prepared account (control)**. Its nine checks pass.
5. Open **Bring your account**, press **Start from the current account**, change a value, and press **Run preflight on this account**.

## Screens

| Screen | What it does |
|---|---|
| Preflight report | Check results and problems with evidence. When a check fails, also the account before and after the fixes |
| Requests to the customer | The problems labelled as customer actions, drafted as requests after a named approval |
| What the agent did | The simulated credential and a hash-chained log of read actions |
| Bring your account | Paste your own account description as YAML and run the same checks |
| Eval | Scores the three sample accounts against stored answer keys |

## How the AI is kept honest

- **Code decides what blocks the install.** Nine plain functions produce the results, and the model is called separately to write a short note above them. Limit: they simplify AWS rules and do not read policy condition keys.
- **The note is checked for numbers, not for meaning.** The app compares runs of decimal digits, and shows a fixed template when the reply has one the facts lack, or is over 600 characters after trimming. Numbers written as words and made-up requests get through, and some wrongly shaped replies cause a server error.
- **A fix is tested before it is marked as re-checked.** It is applied to a copy by itself and the checks run again. It passes when its code and title are gone and no unseen code and title appears, so a worse version of an existing problem slips through. The same rules do the re-check, so this does not prove that AWS will accept the install.
- **Drafting needs a name and the current plan hash.** The server refuses a name that is empty or only spaces, and a hash that does not match. The name is not verified. The hash covers each problem's code, fix and patch but not its evidence, so a change to the evidence alone keeps the old approval valid.
- **The AWS side is simulated.** The project has no AWS library. The credential and the log are built from the list of checks, so they show what a preflight agent would read, not calls that happened.

![Change requests drafted after approval, with the hash-chained audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/byoc-install-preflight/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A -->|YAML document| C[Nine checks]
  C --> R[Findings, fixes, re-check, log]
  A -->|facts for the note| L[Model gateway, optional]
  L -->|reply| G[Number check] --> B
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Documents | YAML, read with PyYAML |
| Page | One HTML file with its own styles and script |
| Model | Optional chat gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/byoc-install-preflight
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn preflight.api:app --port 8052   # open http://127.0.0.1:8052
```

Without `LLM_GATEWAY_URL` the note is the fixed template. The gateway request sends no API key and no model name.

## Technical details

- **Privacy:** the app writes no pasted document to disk. With a gateway set, it receives the release, region, failed check names and counts, or the customer name when the checks pass. The first entry of `x-forwarded-for`, which the sender can set, is passed on as `x-visitor-id`. Without that header the connection address is sent.
- **Input limits:** a document over 100,000 characters is refused. Text that does not parse, or a missing required field, is usually answered with a 422. Some input causes a server error, such as a number where a list belongs.
- **Data:** three sample accounts written in `scenarios.py`, with answer keys in `evaluate.py`.
- **Tests:** 35 tests cover the checks, the approval rules, the note check, the HTTP routes and the eval, including ways to make it fail.
- **Not included:** real AWS reads, sending requests, sign-in and storage.
