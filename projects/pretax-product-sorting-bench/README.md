# Which products can pre-tax health money buy?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pretax-product-sorting-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude Haiku 5.5 and Sonnet 5.6](https://img.shields.io/badge/Claude-Haiku_5.5_and_Sonnet_5.6-D97757)

A shop that takes US health account cards must know which products the accounts may pay for. This page
sorts 80 products with AI models, shows what is still wrong and why, and what a right answer costs.

**Live demo: [pretax-product-sorting-bench.demo.tanglement.ai](https://pretax-product-sorting-bench.demo.tanglement.ai)**

Products and brands are made up. Rules are quoted from IRS pages. Not tax advice.

![80 products in four places, with three figures above them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pretax-product-sorting-bench/docs/screenshot.png)

## Try it

1. Press **Sort the 80 products**. A small model with a short prompt gets 53 right, with 0 wrong yes, at $0.33 for 1,000 products.
2. Switch on **Give it the rule text**. 35 products move. Now 63 are right, at $0.28.
3. Switch on **Ask the larger model when the small one is unsure**. Code sends 15 products on. 66 are right, at $1.43.
4. Press **Quitline Nicotine Gum 4 mg, 100 pieces**. The small model used a tax deduction rule and said no. The larger model said yes, but was never asked.

## What it does

| Part | What it does |
|---|---|
| Three figures | Right of 80, wrong yes, and cost of 1,000 products |
| Four places | Yes with no diagnosis needed, only to treat a diagnosed illness, no, or staff decide |
| Mistakes by cause | Groups every wrong answer, worked out by code |
| Is the difference real? | An exact test on the products where two ways differ |
| Expected and found | What was written down before any answer, and what came out |
| A rule that moved | The 8 wearables asked with and without the IRS answer of September 23, 2026 |
| Product window | Shop text, rule passage, each answer |
| Reset sample data | Back to the start |

## Who runs it this way

- [IRS questions and answers on nutrition, wellness and general health](https://www.irs.gov/individuals/frequently-asked-questions-about-medical-expenses-related-to-nutrition-wellness-and-general-health). Question 15, on wearables, was added September 23, 2026.
- [IRS Publication 502](https://www.irs.gov/publications/p502): supplements, personal use items and general health.
- [IRS Publication 969](https://www.irs.gov/publications/p969): over-the-counter medicine under a spending account.
- [FrugalGPT](https://arxiv.org/abs/2305.05176): cheaper model first.
- [IRS alert on doctor's notes](https://www.irs.gov/newsroom/irs-alert-beware-of-companies-misrepresenting-nutrition-wellness-and-general-health-expenses-as-medical-care-for-fsas-hsas-hras-and-msas), marked by the IRS as historical content.

## How the AI is kept honest

- **No passage, no verdict.** With rule text, the quoted sentence must be word for word in a passage the model was given. If not, code gives the product to a person.
- **Code decides who is unsure.** A product goes to the larger model when the sentence is missing, the passage is about another kind of product, or two differently worded prompts disagree. The limit: when both wordings are wrong in the same way, nothing is sent on.
- **The answers are real and unedited.** Each product got one fresh call per way. The prompts are in `prompts/`, the replies in `data/answers.jsonl`.
- **Labels came first.** The right places and one expectation per way were committed before any call. One expectation failed: no way ever said yes wrongly.
- **Small samples are called small.** Gains that 80 products cannot support read "too close to tell".

![One product with its rule and each answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pretax-product-sorting-bench/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app.py]
  A --> S[bench.py: scores]
  S --> R[rules.py: quote check, send on, test, cost]
  S --> D[(data: passages, products, labels, answers, prices)]
  P[scripts/record.py] -->|once, while building| M[Claude models]
  Q[rank_bm25 search] --> P
  P --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Search | rank_bm25 over 44 passages, 3 for each product |
| Models | Claude Haiku 5.5 (small), Claude Sonnet 5.6 (larger), recorded |
| Page | Static HTML, CSS and JavaScript |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or later. No key or model needed.

```bash
cd projects/pretax-product-sorting-bench
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m pretax_bench.app   # http://localhost:8080
```

`python scripts/record.py` records missing answers, using the `claude` command line tool.

## Technical details

- **Privacy:** no sign-in, no typed input, nothing stored. The switches live in your browser, so visitors stay apart.
- **Limits:** 80 products written for this demo. Search put a right passage in the first 3 for 59 of 72.
- **Cost:** tokens counted by the recording tool, without its own fixed context, times public list prices read 2026-12-31. No discounts.
- **Data:** IRS pages read 2026-12-31. The right places were written by an AI model of the same family that answered, not by a tax professional.
- **Tests:** quote check, send-on rule, unreadable replies, exact test, cost, scoring, routes.
- **Assumption:** a wearable belongs under "Only to treat a diagnosed illness", since Question 15 asks for a medical purpose.
- **Left out:** checkout, doctor's letter forms, buyer data, catalog upload, model training and live model calls.
- **Main choice:** recorded answers, so every visitor sees the same real run. Not taken: live calls.
- **At ten times the size:** record in batches, add meaning-based search beside word search, and have people label a held-out set.
- **People's data:** none is held, so no data protection duty arises from the page. A real shop would hold health purchases and need a legal review.
