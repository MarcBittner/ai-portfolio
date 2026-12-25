# Developer Autofix Platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://developer-autofix-platform-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security scanners find more weaknesses than developers can fix by hand. This app merges what
they report into one queue ranked by risk, and checks each drafted fix before the person who
owns the code is asked to accept it.

**Live demo: [developer-autofix-platform-demo.tanglement.dev](https://developer-autofix-platform-demo.tanglement.dev)**

The repositories, people and findings are invented, and the fix drafts are recorded in advance.

![The ranked fix queue beside a blocked draft](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/developer-autofix-platform/docs/main.webp)

## Try it

1. Press **Reset sample data**, then pick finding F-1 in the queue. It scores 100 points and is overdue.
2. Press **Draft fix**. Draft 1 is blocked because the new library release removes a function the service still calls. Press **Draft again**. Draft 2 passes all four gates.
3. Press **Open pull request**, then **Try to merge as fix-agent**. It is refused. Press the button that starts **Approve and merge as**. The counters and audit trail update.
4. Pick F-4 and press **Draft fix**. A repository comment told assistants to switch off a login check, and the draft that obeyed it is blocked. Press **Draft again** for the clean one.
5. Pick F-2, press **Isolate service**, then **Restore service**. Both steps appear in the audit trail.

## What it does

| Part of the page | What it does |
|---|---|
| Fix queue | Six findings, merged from seven scanner results, highest score first |
| Finding detail | The score and the flagged file; once drafted, each diff and its gate results |
| Coverage by business unit | Open, overdue and fixed findings per unit |
| Audit trail | Up to 30 recent entries |

## Why it is built this way

- **A draft must pass four gates before a pull request.** Scope, silenced warnings, re-scan and tests. The server refuses otherwise. The Terraform and Dockerfile tests are simple text checks.
- **A draft the scope gate fails is not run.** For Python some duplicate definitions slip through, and anything inside the flagged function may change.
- **Merging needs the owner's name.** The server compares the name sent with the request. There is no sign-in, so anyone who sends that name can merge.
- **The score shows its points.** Scanner severity, active exploitation, internet exposure, data held and service tier add up. The weights are fixed in code.

![A draft blocked for changing code outside the flagged function](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/developer-autofix-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] --> A[FastAPI app]
  C[Command line] --> E[Queue and workflow]
  A --> E
  E --> R[Recorded drafts and sample data]
  E --> G[Four gates]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Gates | Python `ast`, `difflib`, in-memory SQLite and PyYAML for the sample tests |
| Page | One static HTML page, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/developer-autofix-platform
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
autofix queue
autofix fix F-1
python -m autofix
```

Then open port 8080, the default.

## Technical details

- **Priority:** 65 points or more is P1, 45 or more is P2, the rest P3. The owner has 14, 30 or 90 days.
- **Isolation:** allowed for an overdue P1 finding that is not fixed. It records the step and changes a flag; no real gateway is touched.
- **Running code:** the Python tests execute recorded drafts that pass the scope gate. The page and API have no way to submit code.
- **Dependency check:** looks in the service code for attribute names that the target version removed.
- **What leaves the app:** the server makes no outside calls and uses no model.
- **State:** held in memory, shared by all visitors and lost on restart.
- **Not included:** real scanner or code host connections, a live model, an editor plugin, sign-in and storage.
