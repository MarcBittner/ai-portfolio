# Staff AI Use Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://staff-ai-use-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams in a Bible translation ministry want help from AI: partner reports, donor letters,
translation checks. Some of that text could put people at risk if it left the building. This
app screens the text first, holds each idea until people have checked the risks, and then
shows whether the pilot is working.

**Live demo: [staff-ai-use-desk-demo.tanglement.dev](https://staff-ai-use-desk-demo.tanglement.dev)**

All teams, partners, places and people are invented.

![Team requests ranked by hours at stake, with the screening panel and risk checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staff-ai-use-desk/docs/desk.webp)

## Try it

1. On **Team requests**, press **Summarize partner field reports**, then **Screen and try**. You see **Do not send**: the report names a restricted place. The safe copy and a table of what was found appear, and no model is called.
2. Press **Draft donor thank-you letters**, then **Screen and try**. The name, email and amount are replaced, and a draft answer comes back with the placeholders. A small fallback model may write it, and the line under the draft says which one did.
3. Press **First-pass back-translation check**. Type a name in **Reviewer** and press **Sign all open as low**. The pilot is now cleared.
4. Under **Pilot results**, press **Log week**. The call is **Change**, because too few of the team used it. Set **Users** to 7, press **Log week** again, then **Move to everyday use**.
5. Open **Shared library** for the approved prompts, then **Report to leaders** and **Write this week's report**. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Team requests | Ideas from each team, ranked by hours a month, with their stage |
| Screen and try | Replaces sensitive details, then drafts an answer from the safe copy |
| Five risk checks | Privacy, security, accuracy, bias, and IP with Scripture text, each signed by a named person |
| Pilot results | Weekly users, uses, fixes and confidence, with a call to continue, change or stop |
| Shared library | Prompts for reviewed use cases, ready to copy |
| Report to leaders | Totals, the call for each request and the next step |

## Why it is built this way

- **Screening happens before the model call.** The rules replace emails, phone numbers, amounts, street addresses, titled names and listed partners. The limit: they only know those patterns and lists, so a bare name can get through.
- **A listed restricted place stops the request.** Removing names is not treated as enough, so the text is not sent. The limit: a place that is not on the list is not caught.
- **A person signs each risk check.** A pilot week is refused while a check is open or marked high. The limit: the demo takes the typed name on trust, with no sign-in.
- **The call is a short written rule.** Fixes, confidence and reach decide it, so a team can read it and argue with it. The limit: it looks only at the latest week.
- **The report is computed by code.** No model writes a figure or a next step.

![A partner report screened: do not send, with each detail replaced](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staff-ai-use-desk/docs/screen.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> A[FastAPI app]
  A --> S[Screening rules]
  S -->|safe copy only| M[Model gateway]
  A --> G[Stage gate and pilot rules]
  G --> D[(Memory, one sandbox per browser tab)]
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

- One container, listens on `$PORT`, `GET /health`, no database. Restarting clears every sandbox.
- Stage: **Review** until all five checks are signed and none is high, then **Pilot**. **Everyday use** needs a press of the button while the latest call is **Continue**.
- Call (`engine.py`): **Stop** if over 30% of checked outputs needed fixes and confidence is under 3; **Change** if nothing was checked, fixes are over 15% or under 60% of the team used it; otherwise **Continue**.
- Model: one call per **Screen and try**, at most 220 tokens. The draft is not checked by code, so a person reads it.
- Not included: sign-in, saved history, connections to other business systems, a real list of places or partners.
