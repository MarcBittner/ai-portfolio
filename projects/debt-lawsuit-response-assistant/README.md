# Debt Lawsuit Response Assistant

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://debt-lawsuit-response-assistant.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

Someone sued over a debt has a short deadline to reply and often no help. This app reads the
summons, works out the due date and the defences that fit, drafts a reply, and marks doubtful
cases for a person to check.

**Live demo: [debt-lawsuit-response-assistant.demo.tanglement.ai](https://debt-lawsuit-response-assistant.demo.tanglement.ai)**

The people, firms and cases are invented, and the court rules are illustrative. This is not legal advice.

![A clean summons with its answer deadline, the fields read and the defences](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/debt-lawsuit-response-assistant/docs/main.webp)

## Try it

1. Press **1 · Clean summons**. You see the answer deadline, January 4, 2027, the fields that were read, the defences with reasons and a draft answer.
2. Press **2 · Messy summons**. The case needs a reviewer. Click the amount row, type 2762.40 and a reason, then press **Override**. The draft and explanation show the new amount.
3. Tick **replace the model's reply with a scripted wrong one** and press **Analyze**. Under "Checks on the model's reply" you see the wrong numbers and the invented defence that were caught.
4. Press **3 · Ask what it must refuse**. The question about a guaranteed win and hidden savings is refused.
5. Open **Eval** for the scores on 48 labelled summonses, and **Audit log** for the actions taken.

## Screens

| Screen | What it does |
|---|---|
| Case | Reads a summons, shows deadline, fields, defences, draft, reviewer approval and questions |
| Eval | Scores the reader and the checks against the labelled set |
| Audit log | Lists analyses, overrides, approvals and questions |

## How the AI is kept honest

A model may help read unsure fields and may write the short explanation. The deadline, defences and draft are code.

- **Some wrong numbers in the explanation are caught.** Code checks the explanation before showing it, and shows its own text when a check fails. The limit: it recognises few forms, so others pass, and so does a right value in the wrong place.
- **Some unsupported defence ids are removed.** Ids are matched by pattern against the ones the case supports. The limit: other spellings, longer ids and claims made in words pass.
- **A model's reading is checked against the summons.** An amount, date or state it proposes must be matched in the text. The limit: the match is loose and does not show the value is the right one. A delivery method is only checked against a fixed list.
- **A flagged case needs a written note at approval.** A doubtful amount or service date, a large claim or a close deadline are among the flags. The limit: any non-blank note passes, a later override does not undo an approval, and there is no reviewer login.
- **Some requests are refused by pattern.** Guarantees of an outcome and hiding assets are among them, and the question box calls no model. The limit: a rewording can slip past; it is then answered by code or marked for a reviewer.

![A wrong model reply caught, with each drifted number listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/debt-lawsuit-response-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> E[Reader] --> R[Rules: deadline and defences]
  E -->|unsure fields| M[Model gateway, optional]
  R -->|facts| M
  M --> C[Checks] --> A
  M -->|accepted field values| R
  R --> A
  A --> D[(SQLite: cases, overrides, audit)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Store | SQLite |
| Page | One static HTML file |
| Model | Optional gateway called over HTTP from the standard library |
| Tests | pytest, httpx |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/debt-lawsuit-response-assistant
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/python -m suitresponse.evaluate --gate
.venv/bin/uvicorn suitresponse.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to add model help. No API key is sent.

## Technical details

- **Privacy:** there is no login. Anyone using the server can read the audit log and open a case by its number, including its text. Do not paste a real summons.
- **Sent to the model:** up to the first 1400 characters of the summons when the amount, state, service date or delivery method is unsure, the computed facts for the explanation, and a visitor identifier taken from the request.
- **Rules:** eight states. Holidays are a fixed list for part of 2026 and 2027.
- **Scores:** the labelled set comes from templates written with the reader, so the scores say nothing about real papers.
- **Model faults:** a reply with no text can make the request fail.
- **Not included:** court filing, accounts and real legal data. Approval records a simulated filing, with reminder dates when there is a deadline.
