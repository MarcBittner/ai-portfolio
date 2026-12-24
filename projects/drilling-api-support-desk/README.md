# Drilling API Support Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drilling-api-support-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A developer builds an app that asks a server for well drilling data, and a request fails or quietly returns the
wrong rows. This desk runs the request, names the cause, corrects it and writes code the
developer can run.

**Live demo: [drilling-api-support-desk-demo.tanglement.dev](https://drilling-api-support-desk-demo.tanglement.dev)**

The API, the wells and the tickets are invented.

![The support inbox with six tickets and one of them open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drilling-api-support-desk/docs/main.webp)

## Try it

1. Open **My query returns an empty list** and press **Run their request**. You see HTTP 200 and no records.
2. Press **Find the cause**. It says both times are in milliseconds and shows the corrected request. The check below it reads "HTTP 200, 60 of 60 matching rows received", and examples in Python and JavaScript follow.
3. Press **Publish to FAQ**, then open the **FAQ** tab. The answer is there, with a how-to page in Markdown.
4. Open **Check a request** and press **Find the cause** on the request that is already filled in. It lists five findings and one corrected request.
5. Open **For engineering**. It lists the API changes that would have prevented the tickets you worked on.

## Screens

| Screen | What it does |
|---|---|
| Support inbox | Six tickets from developers, each with the request they sent |
| Check a request | The same diagnosis for a request you type, with a choice of what the developer wants |
| Data definitions | The fields of the API, with their meaning and units |
| FAQ | The answers you published, with one how-to page in Markdown that holds them all |
| For engineering | Suggested API changes, taken from the causes you found |

## Why it is built this way

- **A fix is run before it is called checked.** The desk sends the corrected request to the API and looks at the rows. A 200 with no rows does not pass. If the developer only wants "some rows", one row is enough.
- **The causes come from fixed rules, not a language model.** The same request gets the same answer. A mistake the rules do not know is not reported, and a misspelled name is matched to the closest real one, which can be the wrong guess.
- **The developer says what they want.** The choices are some rows, the newest reading, or the full set. The request alone does not show which rows the developer wanted. The desk trusts that choice.
- **The code examples are run in the tests.** For each of the six tickets, both the Python and the JavaScript are executed against a running server. That covers these tickets, not each request you may type.

![Five findings on one request, with the corrected version](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drilling-api-support-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|run| A[FastAPI app]
  B -->|find the cause| A
  A --> P[(Invented data API)]
  A --> R[Rules: find and correct]
  R -->|corrected request| P
  P -->|rows| V[Check against what was wanted]
  V --> S[Python and JavaScript examples]
  S --> B
  B --> F[FAQ and engineering list in the tab]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Page | HTML and JavaScript files, no build step |
| Data | `mockapi.py`, which makes the readings in memory |
| Tests | pytest, which also runs the code examples |

## Run it

Needs Python 3.11 or later, and Node 18 or later for the tests. `PUBLIC_URL` is the address written into the code examples.

```bash
cd projects/drilling-api-support-desk
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
PUBLIC_URL=http://localhost:8080 uvicorn apidesk.app:app --port 8080   # http://localhost:8080
```

## Technical details

- **Privacy:** the server stores nothing you type. The FAQ and the engineering list live in your browser tab, and **Reset** clears them.
- **Data:** three wells with 360 readings each. One reply holds at most 100 rows, so a longer answer has to be fetched page by page. The API key in the examples is a demo key.
- **Code:** `mockapi.py` is the invented API, `diagnose.py` holds the rules and `samples.py` writes the examples. FastAPI lists the API at `/docs`.
- **Tests:** they cover each ticket, a missing well, several malformed requests and the API over HTTP.
- **Limits:** a time the desk cannot read is removed, so the corrected request can return more rows than the developer meant. A few odd inputs, such as a superscript digit as the limit, still end in a server error.
- **Not included:** sign-in, real rig data, POST requests and streaming.
