# Why bank and books disagree, and whether the fund's price may go out

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fund-price-hold-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
![Claude Sonnet](https://img.shields.io/badge/Claude-Sonnet-D97757)

At month end a fund's bank and its bookkeeping often disagree. An explanation can add up to the cent and still be wrong, and the fund's price depends on which is true. This app shows every cause that adds up.

**Live demo: [fund-price-hold-check-demo.tanglement.dev](https://fund-price-hold-check-demo.tanglement.dev)**

The funds, the bank, the securities and all figures are made up.

![The verdict and the difference with two causes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-price-hold-check/docs/screenshot.png)

## Try it

1. Press **Compare bank and books**. You read: "Hold the price. One difference has two possible causes: with one the price is $24.32, with the other $24.29."
2. Look at **Difference 1**. The bank paid $42,500.00. Either it pays the audit fee already set aside, or it is a new bill. The page names the paper that settles it.
3. Choose **Cause 2: Cost nobody had set aside**. The sentence changes to "The price may go out at $24.29."
4. Choose **Neither, give it to the accountant**. The price is held again, by up to 2.50 cents a share.
5. Under **How often is it wrong?**, open **Read each wrong case**.

## What it does

| Part | What it does |
|---|---|
| Result sentence | Hold, or may go out, with the price |
| Differences | Cause, lines from both sides, price effect |
| Two tables | Bank statement and books |

## How the AI is kept honest

- **It only proposes.** One recorded answer of a Claude model per month end names causes and line numbers. The prompts and answers are in the repository. No model is called while the page runs.
- **The sum is rebuilt.** Code adds up the cited lines with `Decimal`. A line that does not exist, or a sum a cent off, rejects the answer.
- **Every rival is tried.** Seven small functions, each with the correction the books would need, are tried on the same lines. Two that add up are both shown, with no confidence score.
- **The price effect is read off the entry.** A trade booked twice moves the price only by the gain or loss on those shares.
- **The price rule is fixed.** The price is held when the open and asked differences, added in the worst direction, could move it by one cent a share or more before rounding.

![The wrong cases of the first test run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-price-hold-check/docs/detail.png)

## How often it is right

A helper that never saw the checking code wrote 16 month ends with 96 differences and their true causes.

| Run | Explained | of them wrong | Asked | asked without the true cause | Left open |
|---|---|---|---|---|---|
| First run, shown on the page | 57 | 2 | 21 | 3 | 18 |
| After three repairs | 60 | 2 | 21 | 3 | 15 |

Repaired: matching a delivery to its trade day, repeats booked a day later, and the value of split shares. Both "wrong" cases are shares with two faults, listed as two differences that each show half. In the three "asked without" cases the app names a real and a repeated trade, the test only the repeat. The 15 left open now have none of the seven causes. One model family wrote both test and proposals, so real months will be harder.

## Who runs it this way

- [Anthropic on evaluating agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents), opened while building: grading by code, by a model and by people.

These pages could not be opened from the build machine, so the statements come from web search results:

- [IVP reconciliation](https://www.ivp.in/products/reconciliation-solution/): a rules engine as the record, agents that investigate, and a person who verifies every close.
- [Clarista](https://www.clarista.io/solutions/investment-reconciliation): every difference with its source rows on both sides.
- [17 CFR 270.2a-4](https://www.law.cornell.edu/cfr/text/17/270.2a-4): trades count in a fund's price no later than the next business day.
- [17 CFR 240.15c6-1](https://www.law.cornell.edu/cfr/text/17/240.15c6-1): delivery one business day after a trade.
- [Exchange holidays](https://www.nyse.com/markets/hours-calendars): January 1, 2027 was closed.
- [One fund company's own policy](https://www.sec.gov/Archives/edgar/data/931151/000199937126004122/ex99-h6.htm), Schedule II: an error is at least one full penny per share without rounding. It is that company's policy and no law.

## Architecture

```mermaid
flowchart LR
  B[One page] --> S[__main__.py] --> V[view.py] --> E[engine.py]
  E --> C[causes.py: seven causes]
  F[Bank and books CSV] --> E
  A[Recorded model answers] --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 standard library, `http.server` |
| Money | `decimal.Decimal` |
| Page | HTML, CSS and plain JavaScript, no build step |
| Tests | pytest, ruff |
| Container | `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/fund-price-hold-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m pricecheck
```

Then open http://localhost:8080. `python -m pricecheck.testrun` recounts the test differences.

## Technical details

- **Privacy:** the server takes a fund, a run flag and your choices, all in the address. It stores nothing and accepts no uploads.
- **Limits:** one fund, one month, one currency; opening balances taken as agreed.
- **Tests:** traps, each cause against a hand figure, line order, page counts.
- **Assumption:** trades are recorded on their own day; one reference is one thing.
- **Left out:** loans, options, foreign money, share classes, interest, uploads, sign-in and live model calls.
- **Main choice:** code tries every cause. Not taken: trusting the model's answer or a confidence score.
- **Ten times larger:** matching compares every bank line with every books line, so it would need an index, and results a database.
- **People's data:** none here. Real fund files name payees and investors, so they stay in the firm's systems under its privacy and record-keeping duties.
