# Timed-out transfer resolver

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://timed-out-transfer-resolver-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A team sends cash to households by mobile money. Sometimes the mobile money company does not
answer, so nobody knows whether the money left. Sending again can pay one household twice.
Waiting leaves a household with nothing. This demo locks those transfers, asks the provider
what happened, sends again only when that is safe, and checks the result against the
provider's statement.

**Live demo: [timed-out-transfer-resolver-demo.tanglement.dev](https://timed-out-transfer-resolver-demo.tanglement.dev)**

The households, numbers and amounts are invented, and the provider is simulated.

![Four transfers got no answer and are locked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/timed-out-transfer-resolver/docs/screenshot.png)

## Try it

Visitors share the sample. Press **Reset sample data** first if the headline does not say that 4 transfers got no answer.

1. Press **Send again** on HH-1001. It is refused: KES 15,000 may already have left under reference FR1-1001-A.
2. Press **Check with provider**. Of the 4 transfers, 2 had been paid, 1 never arrived and 1 is still open. Sending all 4 again without asking would have paid 3 households twice: KES 45,000.
3. Press **Send again** on HH-1003, the one that never arrived. It turns to **Paid** under the same reference.
4. Press **Match with provider statement**. It reads 11 payments on the statement and 11 paid in the ledger. HH-1004, the open one, is closed as paid.
5. On HH-1005, type `+000 555 0199` and press **Save number and send**. The declined transfer is paid under a new reference, FR1-1005-B. **Confirmed paid** reads 12. Match the statement once more: nobody was paid twice.

![After the last step: 12 payments on the statement, 12 in the ledger](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/timed-out-transfer-resolver/docs/detail.png)

## What it does

| Part | What it does |
|---|---|
| Check with provider | Asks what became of each transfer with no answer, then closes it, releases it or keeps it locked |
| Send again | Sends a released transfer under its old reference, and refuses a locked one |
| Save number and send | Corrects the number of a declined transfer and sends it under a new reference |
| Match with provider statement | Compares the payments that left the account with the ledger, and names double or unknown payments |
| Activity log | The latest 40 changes, with their time |

## Why it is built this way

- **No answer is its own state, not a failure.** The server refuses to resend a transfer in that state. The limit: if the provider's status service stays down, the household waits until the statement shows the payment or the service is back.
- **The attempt is saved before the provider is called.** A crash in between leaves a transfer marked as sending, and a check after 10 minutes finds out what happened. One database update claims the transfer, so two clicks at once send it once. The bundled database is rebuilt on restart, so only the tests show the crash.
- **The provider is asked again just before a resend.** That covers a first request that arrived late, and a declined one that was paid after all. A payment that lands between that question and the resend is not stopped. The statement shows it afterwards.
- **"No record" is not trusted for the first 10 minutes.** A request may still be on its way. Ten minutes is a choice for this demo, not a provider's promise.

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[api.py]
  A --> R[payouts.py: the rules]
  R --> L[(Ledger in PostgreSQL)]
  R -->|send, status, statement| M[provider.py: simulated provider]
  M --> Q[(Provider's own records)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Data | PostgreSQL 15 through psycopg, with parameterised SQL |
| Page | One HTML file with its CSS and script inside, no build step |
| Tests | pytest and ruff, against a real PostgreSQL |

## Run it

In a container, with its own database:

```bash
docker build -t timed-out-transfer-resolver .
docker run -p 8080:8080 timed-out-transfer-resolver   # http://localhost:8080
```

The tests need Python 3.11 or newer and a PostgreSQL they may empty:

```bash
docker run -d -p 5433:5432 -e POSTGRES_PASSWORD=postgres postgres:15
export DATABASE_URL=postgresql://postgres:postgres@localhost:5433/postgres
pip install -e '.[dev]'
pytest -q
```

## Technical details

- **Provider:** `provider.py` commits on its own connection, so money it moved stays moved when our side fails. It does not reject a repeated reference, so preventing a double payment is left to this code.
- **References:** a transfer keeps its reference until the provider declines it. Declined references are kept, so a late payment under one is still matched to its household.
- **Answers:** a refused action gives 409, a provider that does not answer gives 424, and a number in the wrong form gives 422. The API is listed at `/docs`.
- **Tests:** refused resends, a late payment, a status service that is down, a crash between sending and recording, two clicks at once, a corrected number, and a statement with a double or unknown payment.
- **Data:** it is reset on every restart, also when `DATABASE_URL` points at your own server. Use an empty database.
- **Not included:** a real provider connection, provider callbacks, scheduled checks, approval by a second person, sign-in, more than one payment round, and schema migrations.
