# One front door for requests to a security team

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-request-intake-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Engineers ask a security team for many things: a design check, access, a new supplier, help
with a leak. This app gives a short request an urgency level, a number of days to answer and a
person, and shows each week what is late.

**Live demo: [security-request-intake-desk.demo.tanglement.ai](https://security-request-intake-desk.demo.tanglement.ai)**

The people, teams and requests are invented.

![A triaged request and the weekly scorecard](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-request-intake-desk/docs/main.webp)

## Try it

1. Press **Leaked production key**. It is tier P1, due in 2 days, and goes to incident response. The page quotes the words that set the tier.
2. Press **Request that tries to set its own priority**. It asks to be marked low risk, but gets tier P2, and the page says why.
3. Under **Who is out**, tick **Priya**, whose work moves to the backup. Tick **Sam**: vendor review has no backup, so that work goes to the manager.
4. Press **Move one week forward**, then **close** on a late item. The numbers update.
5. Press **Draft it with the model**, then **Score tiering and routing on labelled requests**.

## What it does

| Part | What it does |
|---|---|
| File a request | For up to 20 new requests: a tier from P1 to P4, days to answer, an owner and the matched words |
| Weekly scorecard | Counts open and late requests, by team, with staffing risks |
| Note for the operating review | A summary by code, and a model draft on request |
| Check the rules | Scores the tier and team rules on labelled requests |

## How the AI is kept honest

- **Code sets tier, days and owner.** The model picks a team on its own. If it differs from the rules, the page asks for a person to confirm.
- **Asking for a low tier is not a signal.** The rules add points for words such as "leaked" or "production". A request worded another way can land in P4, even a real emergency.
- **A missing backup is shown.** The scorecard lists a team that has no backup as a staffing risk.
- **The model note is checked.** It checks ids like `REQ-201`, most digits and a few phrases. A failed check marks the draft as blocked, and the text is still shown. Other wrong claims can pass.

![The scorecard with owners out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-request-intake-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Tier, owner and scorecard in code]
  D[Invented teams and requests] --> R
  A -->|optional| M[Model gateway]
  M --> C[Team pick and note check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Sample data in code, with the visit's changes kept by the page |
| AI | An optional gateway with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. A model is optional. Without `LLM_GATEWAY_URL`, the rules' answer stands and the page says the model was not used.

```bash
pip install -e ".[dev]"
python -m pytest -q
uvicorn secintake.api:app --port 8080   # http://127.0.0.1:8080
```

The gateway request carries no key and no model name.

## Technical details

- **Days to answer:** P1 is 2 days, P2 is 7, P3 is 14 and P4 is 30.
- **Cover:** the owner, then the backup, then the manager.
- **Privacy:** what you type is sent to the model when one is set, so do not type real data.
- **Eval:** 9 hand-written requests, by the same author as the rules. It does not measure accuracy on real requests.
- **Not included:** login, a database and messages to the owners.
