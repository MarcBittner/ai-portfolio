# Staff AI Use Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://staff-ai-use-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams in a Bible translation ministry want help from AI with partner reports, donor letters
and translation checks. Some of that text could put people at risk if it left the building.
This app screens the text, asks people to sign off the risks, and tracks whether each trial
is working.

**Live demo: [staff-ai-use-desk.demo.tanglement.ai](https://staff-ai-use-desk.demo.tanglement.ai)**

All teams, partners, places and people are invented.

![Team requests ranked by hours at stake, with the screening panel and risk checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staff-ai-use-desk/docs/main.webp)

## Try it

1. Press **Summarize partner field reports**, then **Screen and try**. You see **Do not send**, because the report names a restricted place. A safe copy and a table of finds appear, and no model is called.
2. Press **Draft donor thank-you letters**, then **Screen and try**. The name, email and amount are replaced. A draft answer may follow, with a line saying which model wrote it or that none answered.
3. Press **First-pass back-translation check**, type a name in **Reviewer** and press **Sign all open as low**. The trial is cleared.
4. Under **Pilot results**, press **Log week**. The call is **Change**, because too few of the team used it. Set **Users** to 7, press **Log week** again, then **Move to everyday use**.
5. Open **Shared library** for the reviewed prompts, then **Report to leaders** and **Write this week's report**.

## What it does

| Part | What it does |
|---|---|
| Team requests | Ideas ranked by hours a month, with their stage; you can add your own |
| Screen and try | Replaces sensitive details, then asks a model for a draft from the safe copy |
| Five risk checks | Privacy, security, accuracy, bias, and IP with Scripture text |
| Pilot results | Weekly users, uses, fixes and confidence, with a call to continue, change or stop |
| Shared library | Prompts for reviewed use cases, ready to copy |
| Report to leaders | Totals, the call for each request and the next step |

## How the AI is kept honest

- **The pasted text is screened first.** Rules look for emails, phone numbers, amounts, street addresses, names after a title or the word Coordinator, and listed partners. They miss many forms, a bare name gets through, and a new request's task description goes to the model unscreened.
- **A listed restricted place stops the send.** When the pasted text holds one as a separate word, spelled and spaced as listed, no model is called. A place that is not on the short list is not caught.
- **A person signs each risk check.** A trial week is refused while a check is open or marked high. The typed name is taken on trust, with no sign-in.
- **The call is a short written rule.** Fixes, confidence and reach decide it, from the latest week alone.
- **The report is computed by code.** The figures and next steps come from rules, with no model involved.

![A partner report screened: do not send, with each detail replaced](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staff-ai-use-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> A[FastAPI app]
  A --> S[Screening rules]
  S -->|safe copy and task text| M[Model gateway]
  A --> G[Stage gate and pilot rules]
  G --> D[(Memory, one sandbox per visitor session)]
```

## Stack

| Part | Used for |
|---|---|
| Python 3.11 | Screening, gate and decision rules |
| FastAPI, Pydantic | API and input checks |
| One static page, plain JavaScript | The screens |
| OpenAI-compatible model gateway | Draft answers |
| pytest, ruff | Tests and lint |

## Run it

You need Python 3.11 or later.

```bash
cd projects/staff-ai-use-desk
pip install -e ".[dev]"
uvicorn usedesk.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get draft answers. Without it the screening, checks, pilots and report still work, and the page says no model answered.

## Technical details

- One container, listens on `PORT`, `GET /health`, no database. Restarting clears every sandbox.
- Stage: **Review** while any of the five checks is open or high. Otherwise **Pilot**, or **Everyday use** once a request has been moved there and its latest call is **Continue**. The donor letter sample starts there.
- Call (`engine.py`): **No data** before a week is logged. Then **Stop** if over 30% of checked outputs needed fixes and confidence is under 3; **Change** if nothing was checked, fixes are over 15% or under 60% of the team used it; otherwise **Continue**.
- Model: **Screen and try** asks the gateway once, for at most 220 tokens. The draft is not checked by code, so a person reads it.
- Not included: sign-in, saved history, connections to other business systems, a real list of places or partners.
