# Closeout Readiness Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://closeout-readiness-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A supplier of electrical equipment cannot send the invoice for a field project until the
inspection is signed, the test records are on file and the order matches the purchase order.
This desk shows which projects can be billed today, and who to chase for the rest.

**Live demo: [closeout-readiness-desk-demo.tanglement.dev](https://closeout-readiness-desk-demo.tanglement.dev)**

All customers, people and figures are invented.

![The project list beside one blocked project and what is holding its invoice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/closeout-readiness-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Project P-24107 is selected. An inspection item is open and the report is not signed off, so **Release to invoicing** is greyed out.
2. Press **Close item**, then **Record sign-off**, then **Release to invoicing**. The project shows as invoiced and the totals at the top move. **Record payment and close** finishes it.
3. Select P-24118 and press **Record approval** for its change order. A new line says the order total no longer matches. Press **Correct order total**, then **Attach corrected report** for the wrong serial number. The project is ready to invoice.
4. Select P-24121, press **Use sample notes**, then **Log call and pull actions**. New actions appear under **Commissioning**.
5. Press **Draft chase note** for a message grouped by who owes what. **Download status report** gives the portfolio as a CSV file.

The demo data is shared by visitors, so start with **Reset sample data**.

## What it does

| Part | What it does |
|---|---|
| My project portfolio | Lists projects with status, order total, days since manufacture and open items |
| Invoice readiness | Names each thing holding the invoice, who it waits on, and a button that records the fix |
| What is holding invoices | Money held by each kind of problem, and a filter |
| Commissioning | Turns call notes into actions with an owner |
| Draft chase note | Writes a message from the open items |

## Why it is built this way

- **Readiness is worked out from the records each time.** While a project is open, its status comes from the list of open items, so there is no "ready" box to tick. The limit: the records are as good as the buttons pressed and notes logged, and **Attach document** marks a document on file without a file.
- **The server refuses an early release or close.** A release with open items, or a close before invoicing, returns an error. The greyed button is a convenience. The limit: there is no sign-in, so whoever can reach the app can record the fixes first.
- **A model's action text is taken from the call notes.** The app drops a quote that it does not find in the note, comparing in lower case with runs of spaces joined. The limit: a fragment can drop a "not", a blank quote can pass, and the model alone says whether the action holds the invoice.
- **The chase note is built by code.** It lists the open items by the person they wait on. The limit: action wording and owners can come from a model, and the note is a draft.

![Call notes turned into actions that hold the invoice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/closeout-readiness-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> P[(Projects in memory)]
  A --> R[Readiness rules] --> P
  A -->|call notes| N[Note reader]
  N -->|if a gateway is set| M[Model gateway]
  N --> K[Keyword rules]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| State | In memory |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/closeout-readiness-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn closeout.app:app --port 8000   # http://127.0.0.1:8000
```

Without `LLM_GATEWAY_URL`, keyword rules read the call notes and the screen says so.

## Technical details

- **Call notes:** the gateway is called at `/v1/chat/completions` with no key. If the gateway is unreachable or answers with an HTTP error status, or no usable item comes back, keyword rules take over. Some broken replies, such as an empty list of choices, are not caught and the request fails.
- **Owners:** a name from the model is used if that text appears in the note, even as part of a word. With an empty name, the field representative owns the action.
- **Size limits:** the API takes a note of 10 to 1500 characters. One call adds up to 8 actions, and a project holds up to 30.
- **Data:** nine sample projects, with dates counted back from the day of the last start or reset. A restart or **Reset sample data** restores them.
- **Privacy:** call notes go to the gateway when one is set, with a network address as a header. Do not paste real notes into the public demo.
- **API:** the page uses a REST API, documented at `/docs`.
- **Tests:** they cover the sample blockers, refused releases, the CSV report and the quote check on model output.
- **Not included:** sign-in, file uploads, and links to an inspection or accounting system.
