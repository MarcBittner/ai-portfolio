# Shop outreach agent desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shop-outreach-agent-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Heating and plumbing shops lose work when nobody follows up with past customers.
This app drafts who to contact and why, answers simple text replies, and tidies a
messy customer export.

**Live demo: [shop-outreach-agent-desk.demo.tanglement.ai](https://shop-outreach-agent-desk.demo.tanglement.ai)**

All customers, phone numbers and visits are invented. No text message is sent.

![The texting agent beside the who-to-contact list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shop-outreach-agent-desk/docs/main.webp)

## Try it

1. Press **yes** under the chat, then type "tuesday 1pm" and press **Send**. The agent offers times and books one.
2. Press **Restart**, then **gas smell**. The message is handed to a person as urgent.
3. In the list, press **Pause** beside Dana Ruiz. That row changes to skip, with the reason.
4. Drag the slider for maintenance months. The list decides again.
5. Press **Clean it** to see which sample rows were kept, merged or rejected, with reasons.

## What it does

| Part of the page | What it does |
|---|---|
| The texting agent | Reads a customer reply, books a time or hands off to a person |
| Who to contact, when and why | Decides contact, wait or skip for seven sample customers |
| Messy export in, clean customers out | Cleans names, phones and dates and keeps the first valid row for each phone |

## Why it is built this way

- **Each decision comes with a reason.** The rule that chose contact, wait or skip writes a sentence saying why. Limit: the reason explains the rule, not whether the rule is right for that customer.
- **Listed risk words bring in a person.** Safety, dispute and price words hand the chat off. Limit: stop is checked first, and words match inside others, so "issue" counts as "sue".
- **A do-not-text customer is skipped.** That flag is checked before the other rules. Limit: flags found by the cleaner are not fed into the list.
- **A rejected row says why.** In an export with at least three columns, a row without a name, a ten digit phone or a real date is set aside. Limit: other fields are not validated.

![A sample export cleaned, with merged and rejected rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shop-outreach-agent-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One page] --> A[Agent rules and booking steps]
  P --> D[Contact decision rules]
  P --> C[Export cleaner]
  D --> S[Sample customers]
  A --> H[Hand off to a person]
```

## Stack

| Part | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Agent | Written word patterns and a small booking state machine |
| Page | One static HTML page with a small script |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. No model or key is needed.

```bash
cd projects/shop-outreach-agent-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn outreach_desk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **No model:** the agent is a written policy. No language model is called.
- **Fixed values:** the list is decided as of 15 January 2026. The four appointment times are fixed text and no calendar is updated.
- **Conversation state:** the browser sends it with each message. After a hand off or opt out, a later "yes" is still offered times, so a real system would need to remember that.
- **Settings:** maintenance months, estimate follow up, lapsed months and texts per 30 days are sliders. The replacement age limit has no slider on the page.
- **Privacy:** the pasted export is cleaned and returned, and the app does not store it. Do not paste real customer data into the demo.
- **Cleaner:** it reads a simple comma separated format with quoted fields, not multi-line ones.
- **Tests:** they cover the agent, the decision rules and the cleaner.
