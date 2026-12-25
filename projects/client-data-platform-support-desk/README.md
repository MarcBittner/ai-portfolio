# Data platform support desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-data-platform-support-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A client's morning report is wrong and the support team is on a deadline. This app takes the ticket
from complaint to close: find the cause, test a fix, apply it and draft the message to the client.

**Live demo: [client-data-platform-support-desk-demo.tanglement.dev](https://client-data-platform-support-desk-demo.tanglement.dev)**

All clients, tickets and figures are invented.

![A ticket with its failed checks and the queue by deadline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-data-platform-support-desk/docs/main.webp)

## Try it

1. Press **Reset demo**, since visitors share the tickets. The most urgent one opens: INC-4101, a new store missing from a sales dashboard. **Every order line is in the report** says **Fail**, with 2 missing of 16.
2. Press **Diagnose**. It says the fact table loads before the store dimension, names the two dropped lines, and shows the new value under **Proposed**.
3. Press **Test on a copy**. The four checks pass and Harbor Point appears in the test result, while the report above it stays as it was. Press **Apply and re-run**.
4. Press **Close ticket**. It is refused, since no update has been drafted since the fix. Press **Draft client update**, then **Close ticket** again. **Client runbook** gains a row.
5. Pick another ticket from the list: a renamed column, order lines counted twice, or late corrections that were skipped.

## What it does

| Part | What it does |
|---|---|
| Queue | Four tickets, least time left first, closed ones last |
| Last night's load | Four data checks and the totals by store, as the report shows them now |
| Find the cause | The cause, with the rows or the error that point to it |
| Change the control table, test, apply | One setting to change, tried on a copy before it goes live |
| Tell the client, then close | A drafted update. The app does not send it |
| Client runbook | Symptom, cause, change and prevention for each closed ticket |
| SQL the loader ran | Statements from the loader's log for today's load. INC-4102 lists none before its fix |

## How the AI is kept honest

- **Code finds the cause, not the model.** It looks for four symptoms in the failed run, one for each fault in these tickets. A different fault with a matching symptom gets the wrong name. One such case was tried: the proposed fix then failed its test run.
- **A fix is judged by the data.** The proposed setting runs on a copy, and **Apply and re-run** opens only when the four checks pass there. The checks compare line ids and the grand total with the client's extracts. They do not catch a line moved to another known store, or a wrong amount in the extract itself.
- **The model words the update, code states the total.** In a test, a draft quoting 4746, and one saying fixed before the fix, were replaced by a plain template. In a test, "working perfectly again" before the fix, and an amount spelled out in words, got through. Read the draft.
- **A ticket closes only after the fix and a new draft.** The checks must pass and the update must be drafted after the fix. The app does not check that the draft reports the fix or that anyone sent it. In a test, a draft saying "still broken" let the ticket close.

![The applied fix and the update for the client](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-data-platform-support-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Client extracts] --> L[Loader steered by a control table]
  L --> Z[Bronze, silver and star schema in SQLite]
  Z --> C[Four data checks]
  C --> D[Diagnosis in code]
  D -->|one setting| T[Test on a copy]
  T -->|checks pass, then apply| L
  K[Ticket and fix state] --> M[Language model, optional]
  M --> V[Draft checks]
  V -->|pass| U[Client update]
  V -->|fail| P[Plain template]
  P --> U
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Data | SQLite in memory, through the Python standard library |
| Model | Optional, over a chat completions request |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m supportdesk
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to turn the model on. The app sends no key or model name. Without the variable the template is used.

## Technical details

- **Privacy:** there is no sign-in, and visitors share one set of tickets. With a model on, the ticket number, the report name, the client's words and whether the fix is in go to the gateway.
- **Model replies:** in a test, a refused connection gave the template, and a reply with null content returned an error and no draft.
- **Platforms:** the tickets name Azure Data Factory, Databricks and Fabric. The app does not connect to them; it runs a small load of its own in SQLite.
- **Tests:** they include the four faults, the ticket step order and draft checks.
- **Not included:** sign-in, storage, alerting and sending mail.
