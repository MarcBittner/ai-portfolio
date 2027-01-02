# Which buyers first, so the money lasts until they pay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://first-buyer-cash-plan.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A small team has a tool that tests whether a robot keeps its rules. Four kinds of buyers say they are
interested. The team can afford to chase one kind first. This page works out which one, month by month.

**Live demo: [first-buyer-cash-plan.demo.tanglement.ai](https://first-buyer-cash-plan.demo.tanglement.ai)**

All data is invented. The result says nothing about any real market.
The starting cash, $1,650,000, was chosen so that the sample case has an answer at $240,000 and none at the other three prices.

![The answer and the four kinds of buyers at a trial price of $240,000](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/first-buyer-cash-plan/docs/screenshot.png)

## Try it

1. Leave **$240,000** chosen and press **Work out the plan**. The answer is test ranges: with them the money lasts in 26 of 27 timing cases.
2. Read **27 said yes. 10 could really buy.** Press **Open the 27 interviews that said yes**. Each quote shows what is missing.
3. Look at the row **Program offices**. It has the largest yearly license, but its first payment comes in October 2028, two months after the money is gone.
4. Choose **$480,000** and press **Work out the plan**. The answer becomes "None yet". A line compares: each trial brings twice as much, and is over what 7 of 10 buyers can sign or have budgeted.

**Take the tour (4 stops)** walks the same path. **Take the plan with you** downloads the months as CSV.

## What it does

| Part | What it does |
|---|---|
| Price of a three-month paid trial | Four prices: $120,000, $240,000, $340,000 and $480,000 |
| Answer | Which kind to sell to first, "Too close to call" with the one question to ask, or "None yet" with the smallest gap |
| Four rows | Real buyers, first payment, cases where the money lasts, three-year sales, most cash needed, month it carries itself |
| Folds | Month table (usual and late side by side), all interviews, assumptions and sources |

## Why it is built this way

- **Interest is not demand.** A buyer counts only when the notes hold a budget, who signs, by when, and the result needed. Budget and signer must reach the price. The marks are set by hand next to the quote.
- **Money arrives late, and differently for each kind.** Signature, trial and license can each be early, usual or late: 27 cases, times 4 kinds and 4 prices, is 432 runs. Nothing is random.
- **Buying rules are in the code.** Over $350,000 a test range takes longer to sign. Cutting one requirement into two purchases to stay under the line is refused. In the late case a new government trial waits out a stopgap budget.
- **The choice follows one sentence.** At least two real buyers, money lasting in at least 24 of 27 cases, then the most three-year sales.
- **The cash is worked twice.** A second running balance agrees in all 432 runs, and one plan was worked by hand.

![Program offices pay late, and the line that compares two prices](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/first-buyer-cash-plan/docs/detail.png)

## Who runs it this way

As read on 1 January 2027. The FAR pages carry the effective date 13 March 2026; agencies may follow newer wording.

- [A post on chasing early deals](https://steveblank.com/2024/04/16/founders-need-to-be-ruthless-when-chasing-deals/): ask for success criteria, timeline, budget and purchase authority.
- [Research-to-market team training](https://www.nsf.gov/funding/initiatives/i-corps/about-teams): interview customers and partners to judge commercial potential.
- [A guide to subscription cash](https://www.forentrepreneurs.com/saas-metrics-2/): money goes out for a customer long before it comes back.
- [FAR 2.101](https://www.acquisition.gov/far/2.101), [13.003](https://www.acquisition.gov/far/13.003) and [13.500](https://www.acquisition.gov/far/13.500): the $350,000 line, no splitting, and the wider way for commercial products.
- [10 U.S.C. 4022](https://www.law.cornell.edu/uscode/text/10/4022): production after a competed, successful prototype without a new competition.
- [15 U.S.C. 638](https://www.law.cornell.edu/uscode/text/15/638): SBIR Phase III.
- [CRS R46595](https://www.everycrsreport.com/reports/R46595.html): stopgap budgets and new starts.
- [NIST AI Risk Management Framework](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/): measures 2.5 and 2.6.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[server.py]
  S --> P[page.py]
  S --> C[export.py]
  P --> E[engine.py]
  C --> E
  E --> D[(JSON files)]
```

## Stack

| Layer | Choice |
|---|---|
| Server and page | Python 3.11 standard library, HTML made on the server, no script |
| Data | Two JSON files |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/first-buyer-cash-plan
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m buyercash
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no cookies, no sign-in, nothing stored. The price is kept in the address.
- **Limits:** every finished trial is assumed to become a yearly license. Each kind is sold alone; a second kind is a later decision. No AI is used.
- **Data:** all invented. The interviews and costs were committed before the engine. Later, only the wording of quotes and source notes changed.
- **Tests:** each buying rule, both special answers and the download.
- **Assumptions:** 5 extra months over $350,000; a stopgap ends in January; government licenses are paid monthly after use.
- **Left out:** uploads, a list to edit, market size, buyer scores and charts. Each is a second job.
- **Main choice:** pages made on the server, so there is no build step. Not taken: a browser app that keeps state.
- **At ten times the size:** interviews need a database and a second person to check each mark, and mixes of kinds need a search.
- **Data location and duties:** no personal data is held. Real interview notes would need consent and a retention rule.
