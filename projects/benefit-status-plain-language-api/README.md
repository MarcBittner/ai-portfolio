# Explaining a benefits status in plain words, then checking it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://benefit-status-plain-language-api.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A person who applied for help with food or health costs sees a code such as `VERIF_PEND`. They
need to hear what to send and by what date. This demo writes that message and checks it against
the case record.

**Live demo: [benefit-status-plain-language-api.demo.tanglement.ai](https://benefit-status-plain-language-api.demo.tanglement.ai)**

The cases and people are invented.

![A status message with the checks that were run on it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/benefit-status-plain-language-api/docs/main.webp)

## Try it

1. The page opens on `Waiting on two documents`. Press **Explain this status**. The message names both documents and the deadline, with the checks listed under it.
2. Under Bad drafts press `Give the applicant an extra week`, then `Tell them not to worry, it will go through`. Each shows BLOCKED and the reason.
3. Pick `Not approved, can appeal` and press **Explain this status**. The message says why and how long there is to appeal.
4. Pick `The record contradicts itself` and press **Explain this status**. No message is written.
5. Pick `Approved`, then press **Check this message**. The filled-in text is blocked.

## What it does

| Part | What it does |
|---|---|
| Applications | Lists sample case records to explain |
| Bad drafts | Shows prepared messages that the checks block |
| Check your own wording | Runs the checks on text you type, except for the conflicting record |
| Audit | Lists approve and reject decisions by time and case |
| Eval | Shows which prepared drafts the checks caught |

## How the AI is kept honest

A model is optional. With a gateway set, **Ask the model to write it** sends the case facts for samples that get a message, and code checks the reply. **Explain this status** uses a fixed template.

- **A model draft that fails a check is replaced.** The template message is shown instead, with the reason. The limit: the checks are pattern matches, and "Pay 50 dollars to keep it" passes.
- **Some dates and amounts are compared with the record.** A changed date written like "January 15, 2027", or a changed amount like "$300", is blocked. The limit: an extra date written "Jan 15" passes, and so does "$292k" in place of "$292".
- **Plain language is checked.** A message with a rounded reading grade above 8.0, over 500 characters or with listed agency words is blocked. The limit: the grade is an estimate from syllable counts.
- **One marked sample gets no message.** Its record says approved and also gives a denial reason. The limit: it is on a hand-written list, and no code detects other conflicts.

![The checks blocking a message typed by a visitor](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/benefit-status-plain-language-api/docs/after.webp)

The choice of rules over a second model is in [docs/decision-record.md](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/benefit-status-plain-language-api/docs/decision-record.md).

## Architecture

```mermaid
flowchart LR
  B[Browser or other service] --> A[FastAPI app]
  R[Sample case records] --> A
  A --> T[Template]
  A -->|optional| M[Model gateway]
  T --> C[Checks]
  M --> C
  A --> L[Audit list]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional gateway, set by `LLM_GATEWAY_URL` |
| Storage | No database; runs and the audit list are kept in memory |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/benefit-status-plain-language-api
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **API:** `GET /v1/applications/{ref}/status` returns the record. `GET /v1/applications/{ref}/explanation` returns a message, or none for the conflicting record; add model=true to the query to ask the model. `POST /v1/applications/{ref}/check` checks your text against a record that gets a message.
- **Check list:** status, dates, dollar amounts, documents, appeal rights, promise phrases and plain language.
- **Gaps:** an extra request for something outside the sample document list passes, such as a birth certificate. "You are sure to get it" also passes.
- **Privacy:** when a gateway is set, it receives the program, status code and other case facts, plus the first forwarded address or else the caller's.
- **Audit list:** the last 50 entries are shared by visitors, with no sign-in. Sending is simulated.
- **Model replies:** an unset or unreachable gateway, or a text reply with no JSON object, gives the template for samples that get a message. Another unexpected shape can cause an error.
- **Eval:** `python -m gate.evaluate` runs prepared drafts and exits 1 on a miss. It measures the checks, not a model.
- **Tests:** pytest covers the prepared drafts, template reading level, model fallback and the API.
