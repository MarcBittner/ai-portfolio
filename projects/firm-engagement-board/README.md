# firm-engagement-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://firm-engagement-board.demo.tanglement.ai

![engagement board screen](docs/screenshot.png)

An accounting firm owner asks three questions every week: what is stuck waiting on a client, what will miss its date, and what work has not been billed. This board answers them and drafts the reminder to the client. The firm, staff and clients are invented.

## Try it

1. Press **Reset sample data**. The board shows every engagement by stage, with totals and each person's open hours against their week.
2. Open **Alder Dental Group**. It is at risk: due in five days with two documents missing, so its first task reads **Needs documents**.
3. Press **Draft follow-up with AI** for an email that asks for exactly those documents. Nothing is sent.
4. Press **Mark received** on both documents, then **Complete** on the first task. The card moves to *In progress*.
5. Press **Log time** and watch unbilled value rise at that person's rate.

## Why it is built this way

- Stage and risk are calculated from tasks and document requests, not typed in, so the board cannot disagree with the work.
- The API enforces task order and the document rule. The disabled button is only a convenience.
- A language model writes the email and code checks it: every missing document named, the client asked to send it, nothing claimed as attached. A failed draft, or a model that is down, gives the plain firm template, and the screen says which one you are reading.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL.
- React 18 and TypeScript, built with Vite.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL and Vitest for the board logic, both run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, multiple firms, schema migrations.

```sh
docker build -t firm-engagement-board . && docker run -p 8080:8080 firm-engagement-board
```
