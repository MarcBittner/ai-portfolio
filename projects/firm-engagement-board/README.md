# firm-engagement-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://firm-engagement-board.demo.tanglement.ai

![engagement board screen](docs/screenshot.png)

Practice management for an accounting firm. It answers three questions a firm owner asks every week: what is stuck waiting on a client, what will miss its date, and what work has not been billed.

## Try it
1. The board shows every engagement by stage, with totals and each person's open hours against their week.
2. Open **Alder Dental Group**. It is at risk: due in five days with two documents missing, so its next task is locked.
3. Press **Draft follow-up with AI** for an email that asks for exactly those documents. Nothing is sent.
4. Mark both documents received. The engagement moves to *In progress* and the task can be completed.
5. Log an hour and watch unbilled value rise at that person's rate. **Reset sample data** starts over.

The firm, staff and clients are invented.

## Why it is built this way
- Stage and risk are calculated from tasks and document requests rather than typed in, so the board cannot disagree with the work.
- The API enforces task order and the document rule; the disabled button is only a convenience.
- A language model writes the email, and code checks the draft: every missing document named, the client asked to send it, nothing claimed as attached. A draft that fails, or a model that is down, gives the plain firm template, and the screen says which one you are reading.

## Technical details
- Python 3.11, FastAPI REST API (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL.
- React 18 and TypeScript, built with Vite.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart.
- Tests: pytest against a real PostgreSQL, Vitest for the board logic; both run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint; without it the template is used.
- Not included: sign-in, multiple firms, schema migrations.

```sh
docker build -t firm-engagement-board . && docker run -p 8080:8080 firm-engagement-board
```
