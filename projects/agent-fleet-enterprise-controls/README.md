# Controls for coding agents: who, what, secrets and proof

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-fleet-enterprise-controls.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security teams want to know what a coding agent may do before it touches real code. This app
checks each agent action against a policy, redacts known secret formats in outputs, keeps a chained log and
shows what a policy change would break before it is applied.

**Live demo: [agent-fleet-enterprise-controls.demo.tanglement.ai](https://agent-fleet-enterprise-controls.demo.tanglement.ai)**

All people, data and secrets are invented.

![A replayed agent run with each action allowed, held or blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-fleet-enterprise-controls/docs/main.webp)

## Try it

1. The page opens signed in as an external contractor. Press **Replay the run**. The 14 actions are decided one by one. Reading `.env` and customer records is allowed, with secrets redacted.
2. Press **Forge the contractor's groups to it-admins**. The edited sign-in is refused because its signature no longer matches.
3. Press **Draft policy**. The page lists the policy templates picked for the written requirement and what they would change.
4. Press **Apply to the fleet**, then **Replay the run** again. The two reads from step 1 are now blocked.
5. Press **Edit an early entry as an attacker would**. The log no longer verifies.

## What it does

| Part | What it does |
|---|---|
| Sign in through SSO | Checks a signed assertion and maps groups to a role |
| Replay the run | Decides allow, hold for approval or deny for each action |
| Draft policy | Picks templates from a requirement and simulates them against the run and 43 labelled cases |
| Audit log | Chains entries with hashes and exports them as JSONL or CEF |
| Kill switch | Denies the actions that follow in your session |

## How the AI is kept honest

- **Code decides each action.** A model only helps pick policy templates and words explanations. A model explanation is shown only if it contains one expected rule id. Its other wording is not checked, and it ignores the kill switch.
- **The model picks from a fixed list.** Template names outside the list are discarded. A pick the requirement patterns do not support is offered unselected.
- **The log detects edits, within a limit.** Each entry's hash covers the one before. The hashes use no key, so rewriting an entry with its hash, or dropping the latest ones, can go unnoticed.
- **Redaction is partial.** It matches known formats. Other shapes pass, and a denial reason can repeat the raw action.
- **The sign-in is a demonstration.** The built-in identity provider signs an assertion for any listed user who is asked for, with no password.

![A drafted policy with its simulated changes and test results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-fleet-enterprise-controls/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Sign-in check]
  A --> P[Policy engine]
  P --> R[Redaction]
  R --> L[Hash-chained log]
  A --> D[Template drafter and explanations]
  D -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, pydantic |
| Page | One static HTML file |
| Data | In memory, one state per browser |
| AI | Optional gateway; keyword patterns and fixed sentences without one |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-fleet-enterprise-controls
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn fleet_controls.api:app --port 8080
```

Then open http://127.0.0.1:8080 in a browser.

## Technical details

- **Policy:** deny wins over hold, hold over allow, and an action matching no rule is denied.
- **Shell commands:** a small splitter checks the parts it finds. It misses some forms, such as a single ampersand or a lone variable assignment, so it is not a safe shell parser.
- **Baseline on purpose:** the starting policy fails 9 of the 43 cases. The four templates picked in Try it clear them.
- **Apply gate:** applying templates that would newly fail a labelled case is refused unless the request forces it. Resetting the policy has no such check.
- **State:** the server keeps the 200 most recently used sessions in memory; a restart clears them.
- **Not included:** a real identity provider, real agents and real enforcement on a machine.
