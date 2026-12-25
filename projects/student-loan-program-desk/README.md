# Student loan program desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://student-loan-program-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A college that lends to its own students has to decide applications, pay out loans, take
payments and follow up late borrowers. This desk does that in one place and refuses some steps
that lending rules forbid, such as paying out too soon.

**Live demo: [student-loan-program-desk-demo.tanglement.dev](https://student-loan-program-desk-demo.tanglement.dev)**

The people, schools, loans and figures are invented.

![An approved application with its rule checks and lending disclosure](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/student-loan-program-desk/docs/main.webp)

## Try it

1. Press **Reset demo data**. On **Applications**, choose "Dana Whitfield", then press **Run decision**. Each rule shows its evidence, with an approval for $18,000.00 and a disclosure.
2. Press **Record borrower acceptance**, then **Send final disclosure**. It is refused because self-certification is missing. Press **Record self-certification** and send it again.
3. Press **Disburse**. It is refused and names the first allowed date, 2026-12-07. Set the date field to that day and press **Disburse** again.
4. Open **Servicing and collections** and choose "Eli Brandt". Press **Post payment** twice. The second press says the reference was already posted and changes nothing.
5. Open **Program settings**, set **Minimum credit score** to 705 and press **Preview impact**. Two undecided applications would change.

The demo is shared, so another visitor's clicks can change what you see.

## Screens

| Screen | What it does |
|---|---|
| Applications | Intake, decision with rule checks, disclosure and the steps to disbursement |
| Servicing and collections | Collections queue, payments, call log, forbearance and the loan ledger |
| Program settings | Edit limits, preview the effect on new applications and publish a new version |
| Reports | Portfolio by school, CSV download and decline reasons |

## Why it is built this way

- **Loan balances are rebuilt from the ledger.** Principal, interest and days past due come from replaying the ledger rows. The limit: the tie-out figure on the report checks the arithmetic, not whether a payment row is right.
- **Program settings are versioned.** Each decision records its version, and a later publish does not rewrite it. The limit: the history is lost on a reset or restart.
- **The decision reads a fixed list of facts.** Age, sex and marital status are not on it, and a test checks that adding them changes nothing. The limit: this is not a fair lending analysis of the facts that are used.
- **Refusals happen on the server.** It refuses a disclosure without self-certification, a disbursement dated too early and an eighth call attempt. A repeated payment reference posts nothing. The limit: dates are a fixed book date and the date you type, not a clock.

![The servicing screen for a late loan with its ledger](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/student-loan-program-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React screens] -->|JSON| V[Django views]
  V --> S[Service: state changes]
  S --> R[Rules: decision, disclosure, replay]
  S --> D[(Database file)]
  V --> D
  V --> R
```

## Stack

| Layer | Choice |
|---|---|
| Screen | React 18 and TypeScript, built with Vite |
| Server | Django 5 JSON API, served by Gunicorn |
| Data | A sqlite3 database file, seeded at start |
| Tests | pytest with pytest-django |

## Run it

Needs Python 3.11 or newer and Node 22. Run these from this folder.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
cd web && npm ci && npm run build && cd ..
. .venv/bin/activate
export PYTHONPATH=src DJANGO_SETTINGS_MODULE=loandesk.settings
sh start.sh   # http://localhost:8080
```

## Technical details

- **Money:** held in whole cents. The APR uses the actuarial method.
- **Days:** the cancel period counts business days with a short list of holidays written in the code.
- **Data:** `start.sh` deletes the database, then migrates and seeds it.
- **Privacy:** there is no sign-in and no roles.
- **Tests:** they cover decision rules, reason limits, protected traits, disclosure figures, business days, payment allocation, forbearance, duplicate payments, the call limit, program versions and the report tie-out.
- **Not included:** links to a credit bureau, loan servicer or payment processor, document delivery, late fees and state notice wording. This is a demo and not compliance advice.
