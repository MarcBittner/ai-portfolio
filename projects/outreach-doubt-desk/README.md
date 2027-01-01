# Outreach doubt desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://outreach-doubt-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react)](https://react.dev/)

Sales and marketing agents write to customers, but each agent sees one system. So a paying customer
gets a cold first message, or an upgrade offer during an outage. This desk checks each message
against five systems and asks a person only the questions whose answer changes what goes out.

**Live demo: [outreach-doubt-desk-demo.tanglement.dev](https://outreach-doubt-desk-demo.tanglement.dev)**

The seller, companies, people and numbers are invented. No email is sent.

![Fourteen agent messages sorted by what may happen to them, with one open question about Halden Freight](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/outreach-doubt-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Of 14 messages, 2 may go. Five wait because the support feed is late. Press **Sync support now**. It brings a P1 ticket at Corvane Biologics: that message stays back, three may go, and one becomes a question.
2. Open **Halden Freight**. An agent wants to send a first message. Billing knows a customer called Halden Group Holdings. Press **Same company**: the first message stays back.
3. Press **Use the renewal message instead**. The plan renews in 39 days. Set **Before it leaves** to **A P1 ticket opens at the company** and press **Approve and send**. It is not sent, and the page says what changed.
4. Press **Mark T-NEW-1 closed**, then **Add a false claim**. The check names three faults in the text. Press **Back to template** and **Approve and send**. Open **Log** to read the message.
5. Open **Quillon Energy**. A similar account exists, but the result is the same either way, so the desk does not ask.

## Screens

| Screen | What it does |
|---|---|
| This morning | Sorts the messages by result, with the open question, the records behind it and the draft |
| Data and rules | Takes your own CSV tables, feed times, limits and approved lines |
| Log | Lists sent messages and your answers, each answer with an undo |

## How the AI is kept honest

- **A doubt is asked about only when it matters.** The rules run once for each way the open doubts could turn out. Same result, no question. Limit: above 8 doubts around one company the desk just asks.
- **A late feed holds only the messages it could spoil.** A late support feed holds messages to customers, not to prospects. Limit: it tests for bad news.
- **The approval is checked again at the send.** A new ticket, an opt-out, an open deal or a changed usage number stops it. Limit: the check sees what the tables hold, not what has yet to reach them.
- **Code reads the text before it may go.** Numbers, dates and company names must be on file, for a model's text and for yours. Limit: a false sentence in plain words can pass.
- **The page says who wrote the text.** A model gets two tries. After that, or without a model, the fixed template is used. Limit: your own edits are checked but not marked.

![The renewal message to Halden Freight, stopped at the send by a new P1 ticket](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/outreach-doubt-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the desk] --> A[FastAPI]
  A --> T[tables.py: read and check rows]
  T --> M[match.py: same company, maybe, or not]
  M --> R[rules.py: decide under each doubt]
  R --> D[draft.py: template and text check]
  D -. optional .-> G[Model gateway]
  A --> S[actions.py: sync, answer, send]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Model | Optional gateway with the `/v1/chat/completions` format, through httpx |
| Data | CSV tables held by the browser, no database |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/outreach-doubt-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn doubtdesk.main:app --port 8080
```

Then open http://localhost:8080. For a model, set `LLM_GATEWAY_URL`, and if needed `LLM_MODEL` and `LLM_API_KEY`.

## Technical details

- **Privacy:** the desk lives in the browser's local storage. The server calculates and keeps nothing. A model gets the first name, company, approved lines and plan facts, not the email address.
- **Limits:** 60 messages, 300 rows a table, 400 kB a request, and 300 model calls a day (`LLM_DAY_CAP`).
- **Matching:** a shared company domain joins two records, and so does a CRM id with a similar name. A similar name alone, or an id alone, is a doubt.
- **Sync:** no real system is connected. The sample holds the new rows back.
- **Tests:** the sample morning was decided by hand before the code and is a test.
- **Assumption:** an open deal is checked first, then the person, the fit, tickets and quiet days.
- **Left out:** real email, connectors, sign-in, and measuring replies, because the sample has no outcomes.
- **Main choice:** try each way the doubts could turn out. A match score with a cut-off is simpler, but it asks about harmless doubts and hides costly ones.
- **At ten times the size:** keep the desk in a database, and decide again only for companies that changed.
- **Legal duties:** real contacts need a lawful basis, a working opt-out and deletion on request.
