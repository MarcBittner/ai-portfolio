# Billing Plan Change Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://billing-plan-change-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An insurer changes a few settings of a billing plan. Weeks later, customers who paid on time get
cancellation notices, and nobody knows which setting did it. This app bills a book of policies
under the old and the new plan before the release. It names the setting behind each fault and
says which part of the change is safe.

**Live demo: [billing-plan-change-check-demo.tanglement.dev](https://billing-plan-change-check-demo.tanglement.dev)**

The plan, the policies and the house rules are invented.

![The verdict on a plan change, with what each setting touches, repairs and breaks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/billing-plan-change-check/docs/screenshot.png)

## Try it

1. Read the verdict. 5 settings changed, and 10 of 40 policies break a house rule that they keep today.
2. Press the policy `DF-20127`. Under **New plan**, a premium increase changes invoice 3 after it was sent. The customer pays the amount on the paper, and the policy is cancelled over the $87.48 that is left.
3. In the row **Invoice sent before due date, days**, press the button **Use** that offers 22 instead. That is the value nearest to the new one that breaks no rule for the policies in this list.
4. In the row **Installments a spread may change**, press **Take out**. The verdict changes to "may be released", and the change still repairs 4 policies.
5. Press **Write the release note**, or set **Days to pay, at least** to 25 and press **Check again** to see the verdict turn.

## What it does

| Part | What it does |
|---|---|
| The settings that change | What each setting touches, repairs and breaks, and what to do with it |
| Policies | The faults of each policy, in words, and the settings behind them |
| Plan in use and New plan | The invoices of one policy side by side, with the days on which something went wrong |
| Plans, policies and house rules | Your own XML, CSV and limits |
| Release note | The settings, the repaired policies and those still wrong, as text to copy |

## Why it is built this way

- **Blame is tried out, not guessed.** The book is billed under each combination of the changed settings. A fault is put on the smallest combination that causes it, so two settings that only do harm together are named together. If two combinations of the same size cause it, the first is shown.
- **The advice comes from the same runs.** The part to keep is the one with no new or worse fault, the most repairs and then the most settings. It holds for the policies in the list, not for one that is missing from it.
- **A later invoice means a later payment.** A policy can say "12 days after the invoice". This is how shorter lead days turn a good payer into a late one. Each policy has one habit for its whole term, which real customers do not.
- **Old faults block a release only when they get worse.** A fault that stays as it is today is listed as "Already today". More days, more notices or a bigger jump is listed as "Worse than today" and stops the release. A shift of up to $1.00 or 0.05 times is let go.

![One policy billed under both plans, with the changed invoice and the notice that follows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/billing-plan-change-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: plans, policies, rules] -->|JSON| A[FastAPI]
  A --> P[Plan reader, XML]
  A --> K[Policy reader, CSV]
  P --> C[Check]
  K --> C
  C -->|each combination| E[Billing engine]
  E --> C
  C -->|verdict, causes, safe part| B
```

## Stack

| Layer | Choice |
|---|---|
| API and engine | Python, FastAPI, Pydantic |
| Screen | HTML, CSS and JavaScript without a framework |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/billing-plan-change-check
pip install -e ".[dev]"
pytest -q
uvicorn plancheck.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server keeps nothing between two requests. The browser remembers your input until you press **Reset sample data**.
- **The engine:** down payment, installments, left-over cents, smallest invoice, installment fee, premium changes in the term, short payments, notices and cancellation. Money is counted in whole cents.
- **The house rules:** no sent invoice is changed, no notice or cancellation for a customer who pays each invoice in full, enough days to pay, enough days of notice, no sudden jump, no invoice due after the term.
- **Limits:** 200 policies, 6 changed settings and 200 KB of input per check. The server runs one check at a time, others wait.
- **Tests:** the expected amounts and dates are written out in the tests, most with the sum in a comment.
- **Not included:** late fees, reinstatement, commissions, payments by a mortgage company, state law on notices, and a connection to a billing system. The XML is a format of its own, not that of a product.
