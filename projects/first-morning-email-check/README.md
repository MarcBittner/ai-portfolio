# First Morning Email Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://first-morning-email-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A new customer sends exports from the CRM and the mail system, and each seller should get a morning
email about their own deals. Messy data makes that email wrong without any error. This check shows
which sellers can get it now, and which question holds back the others.

**Live demo: [first-morning-email-check-demo.tanglement.dev](https://first-morning-email-check-demo.tanglement.dev)**

The media company, its sellers and their deals are invented.

![The first question, with the email under each answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/first-morning-email-check/docs/screenshot.png)

## Try it

1. Read the first line: 2 of 8 sellers can get the email. Under the question about Chris Lane's mailbox, press **Choose this** for christine.lane. Two people are held back at once, because that mailbox belongs to somebody else.
2. Press **Use the suggestion** there, and again on each question that follows. The yellow lines are the ones your answer decides.
3. At 8 of 8, press **Load the next day's export**. Seven answers still hold, and only one new stage needs a decision.
4. Open the question about the stage "Pending traffic" in the list and press **Choose this** under **Still open**. Three more totals no longer match the customer's report, and the sellers behind them are held back.
5. Under **Use your own files**, change a line of one or more files and press **Check these files**.

## What it does

| Part | What it does |
|---|---|
| Question | Shows the evidence in the files and one seller's email under each answer, side by side |
| Questions and sellers | Lists what is open, how many sellers each question holds back, and who is ready |
| Did the import come through complete? | Compares open deals after the import with the customer's own pipeline report |
| Settled without asking | Names what the files prove by themselves, such as a date with a day above 12 |
| Install notes | Every decision with its reason, and the questions left for the customer, ready to paste |

## Why it is built this way

- **A question matters only if it changes an email.** For each question the check works out all emails under each likely answer, with the other questions at the answer given or suggested. A seller waits only for questions that change their own email or total, so two can start before anything is answered.
- **The customer's report decides where it can.** For amounts and stage names the check tries the combinations and suggests what makes every total match. When won and lost both fit, a short word list decides, and the reason says so.
- **A doubtful email is held back.** If two sellers have the same mailbox, or a total does not match, the sellers wait and the screen says why.
- **A missing account is named.** If the export lacks an account, the seller's email lists the open deals it could not cover.
- **A model may only suggest.** With `LLM_GATEWAY_URL` set, a language model can explain an unknown stage name. It sees stage names and nothing else. If its answer would break the customer's report, the rules answer and the screen says why.

![A stage read the wrong way: the totals no longer match and three sellers are held back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/first-morning-email-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  E[Seven CSV exports] --> B[React page, keeps files and answers]
  B -->|files and answers| F[FastAPI]
  F --> S[SQLite in memory: tables, answers, SQL views]
  S -->|emails and totals per answer| B
  F -->|stage names only, optional| M[Language model]
```

## Stack

| Layer | Choice |
|---|---|
| Check | Python 3.11, SQLite views in `schema.sql` |
| Server | FastAPI, Uvicorn |
| Page | TypeScript, React 18, Vite |
| Tests | pytest and Vitest |

## Run it

Needs Node 22 and Python 3.11, or Docker.

```bash
cd projects/first-morning-email-check/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn firstmail.main:app --port 8080
```

Or with Docker, from `projects/first-morning-email-check`:

```bash
docker build -t morning-check .
docker run --rm -p 8080:8080 morning-check
```

Then open http://localhost:8080.

## Technical details

- **Files:** users, mailboxes, accounts, contacts, deals, sent mail, and the customer's report. Common CRM column names are recognised. At most 3000 rows each and 2 MB together, and at most 40 open questions. Amounts in dollars only; others are reported as unreadable.
- **Email rules:** open deals that close within 7 days without a next step, whose close date has passed, or whose account got no message for more than 14 days. At most five lines.
- **Same account:** the same website in the same market is suggested as a duplicate. In two markets it stays two accounts.
- **Deals of people who left:** the suggestion is the seller who wrote last to the account, within 45 days.
- **Privacy:** the server keeps nothing, so a restart loses nothing. The work stays in the browser tab.
- **Model settings:** `LLM_GATEWAY_URL`, and if needed `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT`.
- **Not included:** live links to a CRM or mail system, app consent and sign-on, sending the email, and writing back to the CRM.
