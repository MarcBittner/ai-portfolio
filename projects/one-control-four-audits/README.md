# One control, four audits

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://one-control-four-audits-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A company owes four security audits in one year: SOC 2, ISO 27001, FedRAMP and CMMC. They test the
same controls with different limits, dates and consequences. This page tests one set of evidence
against all four, says which audit can keep its date, and asks each system owner once, not four times.

**Live demo: [one-control-four-audits-demo.tanglement.dev](https://one-control-four-audits-demo.tanglement.dev)**

The company and its evidence are invented. The limits are sample values, not the text of the standards.

![Four audits tested against one set of evidence, with CMMC stopped](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/one-control-four-audits/docs/screenshot.png)

## Try it

1. Read the headline. CMMC should not go ahead on 22 February: multifactor sign-in on the build farm needs 60 days, and it may not wait on a plan of action. On the right, the same 96% passes SOC 2 and ISO 27001.
2. Press **Use this** beside "Take Build and image farm out of the CMMC boundary". All four audits can keep their dates. The line says what must be true for that.
3. Press **Load Friday's evidence**. Encryption on the government platform fell to 82%. FedRAMP stops. CMMC goes on with the item on its plan. SOC 2 and ISO 27001 do not ask.
4. Press **Use this** beside "Move FedRAMP to 22 Mar 2027". One week clears the encryption fix, and the kept logs reach 365 days on the same day.
5. Scroll to **Ask each owner once** and press **Save as CSV**. **Note for the CIO and the Audit Committee** has the decisions in words.

## What it does

| Part | What it does |
|---|---|
| Four audits | A verdict for each date, and the changes that would let a stopped audit go ahead |
| What the evidence is worth in each audit | 12 controls by four audits: proven, export due, fix due, or open on the day |
| Control panel | Readings by system, the limit in each audit, what a failure means, and one answer that is true for whoever asks |
| Ask each owner once | The evidence calendar, by owner |
| Note for the CIO and the Audit Committee | Verdicts, decisions, and who has to accept which risk |
| Your own dates, boundaries and evidence | Dates, scope, pasted readings, or your whole book as JSON |

## Why it is built this way

- **One failure, four consequences.** A missed SOC 2 test stays in the report. An ISO 27001 gap needs a corrective action. An open high risk stops FedRAMP. A CMMC gap may wait on a plan only if it costs one point, or is the encryption practice, and the score is 88 or more. The limit: these are the main rules, and an assessor decides.
- **The past cannot be repaired.** SOC 2 is cut into test windows over its period. A window that ended without a passing reading is an exception, whatever comes later. The limit: the page does not weigh how serious the exception is.
- **Some figures cannot be hurried.** Kept logs grow by one day a day. So the page counts the days to 365 and does not offer a faster fix. The limit: it assumes that logs are kept from the reading on.
- **The calendar uses the fewest dates.** For each control and system it takes the window that ends first, places the export there, and lets it count for each audit whose window is open. The limit: it does not balance an owner's week.

![One failed control stops FedRAMP and goes on the CMMC plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/one-control-four-audits/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, holds the book] -->|whole book| A[FastAPI]
  A --> M[model.py: checks the book]
  M --> E[engine.py: windows, verdicts, options, calendar]
  A --> R[register.py: pasted readings]
  E --> B
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | React 18, TypeScript, Vite |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/one-control-four-audits
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
uvicorn fouraudits.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the page sends the whole book with each request. The server works it out and keeps nothing. The browser tab remembers the last book that worked.
- **Verdicts look at the day itself:** the page assumes that each fix starts today and takes the days its owner gave. If today moves on and the fix has not landed, shorten those days yourself.
- **Point audits:** ISO 27001, FedRAMP and CMMC want a passing reading that is still fresh on the day. The newest reading counts.
- **CMMC score:** 110 less the points of controls open on the day, less the points you enter for practices that are not on the page.
- **Limits:** 12 systems, 40 controls, 3,000 readings, 600 KB a request.
- **Not included:** collecting evidence from systems, monthly FedRAMP reporting after the authorization, sign-in, and saved books.
