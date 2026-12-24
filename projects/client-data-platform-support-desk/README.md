# Data platform support desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-data-platform-support-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A client calls because this morning's report is wrong, and the support team has a deadline to fix it.
This app takes such a ticket from complaint to close: find why the load failed, try the fix on a copy,
apply it, tell the client in plain words, and write it in that client's runbook.

**Live demo: [client-data-platform-support-desk-demo.tanglement.dev](https://client-data-platform-support-desk-demo.tanglement.dev)**

All clients, tickets and figures are invented.

![A ticket with its failed checks and the queue by deadline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-data-platform-support-desk/docs/main.webp)

## Try it

1. The most urgent ticket is open: INC-4101, a new store missing from a sales dashboard. **Every order line is in the report** says **Fail**, with 2 missing of 16.
2. Press **Diagnose**. It says the fact table loads before the store dimension, names the two dropped lines, and shows the new value under **Proposed**.
3. Press **Test on a copy**. The four checks pass and Harbor Point appears in the test result, while the report above it stays as it was. Then press **Apply and re-run**.
4. Press **Close ticket**. It is refused until the client has been told. Press **Draft client update**, then **Close ticket** again. **Client runbook** gains a row.
5. Pick another ticket from the list: a renamed column, a total counted twice, or late corrections that were skipped. **Reset demo** starts over.

## What it does

| Part | What it does |
|---|---|
| Queue | Four tickets, least time left first, closed ones last |
| Last night's load | Four data checks and the totals by store, as the report shows them now |
| Find the cause | The cause, with the rows or the error that point to it |
| Change the control table, test, apply | One setting to change, tried on a copy before it goes live |
| Tell the client, then close | A drafted update. The app does not send it |
| Client runbook | Symptom, cause, change and prevention for each closed ticket |
| SQL the loader ran | Each step with its row count and its SQL |

## How the AI is kept honest

- **Code finds the cause, not the model.** It compares the failed run with the source rows. It knows four kinds of fault, the ones in these tickets. For another kind it says no known cause was found and to escalate.
- **A fix is judged by the data.** The proposed setting runs on a copy, and **Apply and re-run** opens only when the four checks pass against the source system. Those checks do not cover the source itself: if it is wrong, the report is wrong too.
- **The model words the update, code states the total.** A draft is replaced by a plain template if it holds a digit outside the ticket number, one of ten technical terms, or a word such as fixed before the fix is in. These are word lists. In a test, "works perfectly again" and an amount spelled out in words got through, so a person should read the draft.
- **A ticket closes only after an honest update.** The checks must pass and the update must be drafted after the fix. The app checks that it was drafted, not that someone sent it.

![A tested fix and the update for the client](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-data-platform-support-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Client extract] --> L[Loader steered by a control table]
  L --> Z[Bronze, silver and star schema in SQLite]
  Z --> C[Four data checks]
  C --> D[Diagnosis in code]
  D -->|one setting| T[Test on a copy]
  T -->|checks pass| L
  D --> U[Client update]
  M[Language model, optional] --> V[Draft checks] --> U
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page |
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

Then open http://localhost:8080. `LLM_GATEWAY_URL` turns the model on. The request carries no key and no model name, so it needs a gateway that adds them. Without it the template is used, and the page says so.

## Technical details

- **Privacy:** there is no sign-in, and visitors share one set of tickets. With a model on, the ticket number, the report name and the client's words go to the gateway.
- **Loader:** one set of SQL, steered by a table with the store column, load type, key, watermark and step order. That is why each of the four repairs is a setting and not new code.
- **Platforms:** the tickets name Azure Data Factory, Databricks and Fabric. The app does not connect to them. It rebuilds the same kind of load in SQLite each time a ticket is opened.
- **Deadlines:** the minutes left count down from the last start or reset.
- **Tests:** each of the four faults from broken to repaired, the order of the ticket steps, and the checks on a model's draft.
- **Not included:** sign-in, storage, alerting and sending mail. A restart clears the runbook.
