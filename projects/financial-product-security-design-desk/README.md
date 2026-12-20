# financial-product-security-design-desk

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security design done with the business instead of after it. A bank wants to launch a product; the desk takes the customer journey, the revenue model and the regulatory intent, and works out which security controls to build, what each costs in lost customers as well as in dollars, and what the business is agreeing to accept. The output is a decision record the delivery team can build from.

**Live:** https://financial-product-security-design-desk.demo.tanglement.ai (synthetic data for a fictional retail bank, no sign-in)

## Try this (3 minutes)

1. Open the page with **Instant payout to a debit card**. Read the revenue model and the questions to settle with the business owner first: the answers set how often a control fires.
2. In the journey table, see where each step can be attacked: a stolen login at "add a card", a customer talked into sending money at "confirm".
3. In the options table, compare three designs per year. "Everything the checklist lists" puts a step-up on every payout and costs about $216,000 a year in customers who give up. The risk-based option steps up only on risky sessions and costs less overall. At the default 6-week window the checklist option is also too slow to build.
4. Move **Launch window** to 8 weeks, then **Fraud vs plan** to 2x: the recommendation changes, and the table in section 4 shows where.
5. Switch to **Raise mobile check deposit limit** and **Online small-business loan application**. The same engine gives different answers because the exposure, revenue and regulations differ (funds-availability rules for deposits, business due diligence for lending).
6. Read the decision record: owner, requirements for the delivery team, the risk the business accepts, rejected options with their numbers and the loss rate at which to revisit.

## What it shows

- **Design and implementation:** every option is a concrete list of controls placed on journey steps, with build weeks and run cost, and the record lists them as requirements.
- **Domain context:** threats are written in the product's words (account takeover at card add, funds availability on a new account), and each control states which regulatory intent it serves.
- **Partner, not reviewer:** the business changes volume, fraud rate and launch window, and sees the recommendation move. A control that costs more in lost customers than it saves in loss does not get recommended.

## Technical details

- Python 3.11, FastAPI, one static page. No model call: every number is computed by `designdesk/model.py`, so the page is identical offline.
- Expected loss per threat = volume x exposure (bps) x fraud multiplier x product of (1 - effect) over the option's controls.
- Lost customers = sum of session share x abandonment x revenue. Run cost is the sum of control run costs. Build weeks = max(longest control, ceil(total / 2 engineers)).
- Recommendation = lowest total cost among options that fit the launch window; the sensitivity table reruns it at 0.5x to 4x planned fraud.
- All exposure, effect and cost figures are assumptions in `designdesk/data.py`, not measurements.

```bash
cd projects/financial-product-security-design-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn designdesk.api:app --port 8080
pytest -q && ruff check src tests
```
