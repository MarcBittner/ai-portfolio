# Guard Force Invoice Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://guard-force-invoice-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A corporate security manager gets a weekly invoice from the guard vendor. Was every post
covered, by someone allowed to stand it, and is every billed hour owed? This desk checks each
minute and says what to pay, what to dispute and what to ask about first.

**Live demo: [guard-force-invoice-desk-demo.tanglement.dev](https://guard-force-invoice-desk-demo.tanglement.dev)**

All sites, officers, rates and records are invented.

![The week's verdict, and who stood each post](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guard-force-invoice-desk/docs/screenshot.png)

## Try it

1. The page opens on *Short-pay this invoice: $20,320.80 of $22,528.00 now.* The first item is the vehicle gate on Sunday, 01:00 to 04:30. The clock reader was down, so $182.00 is held, not disputed.
2. In **What it rests on**, type `asked twice` and press **No proof came**. The gate now counts as open. The vendor step goes from *Written warning* to *Cure notice*, and the service credit grows by $525.00.
3. Press **Undo**. Type `sign-in sheet` and press **Accept proof**. The $182.00 is paid.
4. Press the first striped orange block on **Parking patrol**. The officer's guard card ended on Wednesday at midnight, so that shift is part paid. Type `renewal letter` and press **Add valid credential**. All three nights are paid, and the fill rate passes its 98 % target.
5. Open **Letter to the vendor** and press **Write the letter**.

## Screens

| Screen | What it does |
|---|---|
| Monday review | The amount to pay, the vendor step, a week of cover per post, and each finding with its evidence and your decision |
| Letter to the vendor | A letter with every disputed and held line, to copy or download |
| Contract terms | Forgiven gap, overtime factor, service credit, fill rate target, cure notice limit, budget |
| Your own files | The same check on your own six CSV tables |

## How the AI is kept honest

- **The model never writes an amount.** It writes the opening of the letter with placeholders such as `{PAY_NOW}`. A draft with a digit in it is refused, and the rules fill in the values.
- **Each amount must be in the right sentence.** Code checks that each placeholder appears once, near a word such as "pay", "dispute", "hold" or "credit".
- **No accusations.** Words such as "fraud" or "lawsuit" send the draft back.
- **The findings need no model.** The rules decide them and write the list under the letter.
- **It works without one.** With no model, a failed call or a refused draft, a plain template is used. The page says which one you are reading, and why.

![A guard card that lapsed in the middle of a shift](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guard-force-invoice-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the case in the browser] --> A[FastAPI: main.py]
  A --> T[tables.py: reads and checks the CSV tables] --> E[engine.py: minute by minute match]
  E --> X[explain.py: reasons and evidence]
  A --> D[actions.py: your decision, then a new review] --> E
  A --> L[letter.py: checks the draft] --> M[Language model, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI |
| Page | TypeScript, React 18, Vite |
| AI | Any OpenAI-compatible endpoint, optional |
| Tests | pytest on shifts worked out by hand, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
pip install -e ".[dev]"
(cd web && npm ci && npm run build)
pytest -q
python -m uvicorn guardforce.main:app --app-dir src --port 8080
```

Set `LLM_GATEWAY_URL` to use a model. `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT` are optional.

## Technical details

- **One reason per minute:** the first rule that stops a minute decides it. Billed always equals payable plus disputed plus held, to the cent.
- **Order of the rules:** outside the week, billed twice, not ordered, not on post, no valid credential, more officers than ordered. Rate and sums come after that.
- **Held, not disputed:** a reader outage, a missing clock-out, or one officer recorded on two posts at once. A record on another post beats an outage.
- **Gaps nobody billed:** cover is measured against the post orders, so an open post shows even when the invoice is honest.
- **Privacy:** the server stores nothing. Your case stays in your browser, and **Reset sample data** replaces it. The model gets the titles of the findings and the vendor step, not your files.
- **Limits:** 1 MB, 1,000 invoice lines, and a cap on overlapping times. The model is called at most 60 times an hour.
- **Time:** all times are local, without a zone. A night when the clocks change is off by one hour.
- **Contract rules are examples.** Yours may treat overtime, breaks or credits differently. This is not legal advice.
- **Not included:** sign-in, sending the letter, payment, live links to badge or scheduling systems, history across weeks.
