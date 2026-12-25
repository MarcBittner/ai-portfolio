# Rank security findings and test the fixes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lambda-finding-fix-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A security engineer often has more findings than developers can fix. This app lists
findings about small cloud functions, ranks them by what each function exposes, and replays
the attack against the old and the fixed code.

**Live demo: [lambda-finding-fix-desk.demo.tanglement.ai](https://lambda-finding-fix-desk.demo.tanglement.ai)**

All services, findings and data are invented.

![The ranked queue of findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lambda-finding-fix-desk/docs/main.webp)

## Try it

1. Read the queue. It says 8 reports, merged into 6 findings. The scanner's "critical" is last.
2. Click the row "Any signed-in user can read any receipt", then press **Replay the attack**. It says Fix verified.
3. Press **Write the note to the engineer**. You see a note for the engineer and where it came from.
4. Press **Show a bad draft being caught**. The sample draft claims the problem is fixed and is rejected.
5. Under the required check at the bottom, press **Run the required check**. The merge is blocked on two lines.

## What it does

| Part | What it does |
|---|---|
| Queue, ranked with service context | Lists findings with score, owning team, sources and days to fix |
| Replay the attack | Runs an attack and a normal request on each of the old and fixed handlers |
| Write the note to the engineer | Writes a short message to the owning team |
| Required check for pull requests | Reads pasted Python and names the lines that match a defect rule |

## How the AI is kept honest

- **The score comes from a fixed sum, not from the model.** It adds reported severity, exposure, data sensitivity, a wildcard permission and a pentest result. The limit: the facts about each service are typed in by hand.
- **"Fix verified" is a test result.** The attack works before and fails after, the fixed code serves the normal request, and the rule for that defect fires only on the old code. The limit: each finding is tried with one attack, written by hand.
- **The model's note is checked.** The sample bad draft, which says the problem is fixed, is rejected. The limit: the check matches text, so "nothing to worry about" and a number written in words pass.
- **The check reads code without running it.** It parses the text and looks for six patterns. The limit: the patterns are narrow, and a query passed on through a second variable gets through.

![The attack replayed against the old and fixed code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lambda-finding-fix-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Score, replay and note check]
  A --> G
  E --> H[Handlers, old and fixed]
  E --> G[Code check]
  H --> C[In-memory cloud stand-ins]
  A -.->|note, if configured| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| Stand-ins | In-memory objects, with SQLite for the offers query |
| AI | A model behind the address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` the note comes from a template and says so.

```bash
cd projects/lambda-finding-fix-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn findfix.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Priority:** a score of 70 or more is P1, fixed within 7 days. 45 or more is P2, 30 days. Below that is P3, 90 days.
- **Model call:** it gets the facts of one finding. No API key and no model name are sent. The caller's forwarded or direct address goes in an `x-visitor-id` header.
- **Waiting:** `LLM_TIMEOUT` sets the network timeout in seconds (170 if unset; the container image sets 100). A 429 reply marked retryable is tried up to four times. A gateway reply in an unexpected shape can make the note fail.
- **Pasted code:** up to 4,000 characters. Text that does not parse as Python gets an error.
- **Tests:** they cover each replay, the ranking, the check and the note rules.
- **Not included:** reading your repositories, calling a cloud provider, and wiring the check into a build. It does not replace a scanner.
