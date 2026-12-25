# AWS design planner: two designs, their price, and where to push back

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-design-tradeoff-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A client says what they need: traffic, uptime, how long they can be down, budget, team size.
This app compares two AWS designs for those needs, with a monthly cost for each and how each
one fails. When none of its designs passes its checks, it says what would have to move.

**Live demo: [aws-design-tradeoff-planner.demo.tanglement.ai](https://aws-design-tradeoff-planner.demo.tanglement.ai)**

The briefs are invented. Prices are rough planning figures, not a quote.

![A support platform brief with a two region design recommended beside a single region one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-design-tradeoff-planner/docs/main.webp)

## Try it

1. Open the page. The **Customer support platform** brief is loaded and the heading reads "Recommended: Two regions, warm standby". The single region design beside it fails four checks.
2. Untick **Must survive losing a whole region**, then set **Availability target (%)** to 99.9 and press Tab. The recommendation moves to the single region containers design.
3. Press **Small team, new product**. The recommendation is "Serverless, one region" at $129 a month.
4. Press **A request to push back on**. The heading reads "Push back: this cannot be had as asked", with the targets that no design meets and the price of the closest one.
5. Press **Explain it to an executive** to get a short summary, from a model or from a template, with a line saying which. Then press **Run the labelled-brief eval**.

## What it does

| Part | What it does |
|---|---|
| Client brief | Picks set phrasings for traffic, size, uptime, limits, budget, engineers, region and compliance out of text |
| What we heard | Shows each requirement with a tag and an edit box |
| Two designs | Shows the stack, monthly cost lines and checks of two of the four reference designs |
| How each one fails | Compares both under a server, zone or region loss, a bad release and deleted data |
| Explain it to an executive | Asks a language model to phrase the result |
| Labelled-brief eval | Runs hand-labelled briefs through the parser and the planner |

## How the AI is kept honest

- **Costs and checks come from plain functions.** The recommendation does too, and the summary model is handed facts built by them. Limit: the summary ignores model gap filling, so it can describe a different plan from the one on screen.
- **A new number throws the summary away.** Digit numbers in the reply are compared with those in the facts, and a stranger shows the template. Limit: "seven" passes, and so does "$15 million" when the facts hold 15 minutes.
- **A model gap value has to match a number in your brief.** Limit: commas are stripped first, and nothing checks that the model put it in the right field, so "2 hours" can be read as 2 minutes.
- **Each requirement says where it came from.** The tag reads stated, model, assumed or edited. Limit: editing a field drops model values, and "stated" means a text pattern matched. "We do not have to survive losing a region" is read as needing it.

![The push back case with the targets no design meets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-design-tradeoff-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Parser and planner]
  A --> G[Model gateway over HTTP]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, one static page |
| Planner | Plain functions in `core.py` |
| AI | An OpenAI-style chat endpoint set by `LLM_GATEWAY_URL`, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/aws-design-tradeoff-planner
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m aws_design_tradeoff_planner.evaluate
uvicorn aws_design_tradeoff_planner.api:app --port 8000
```

Then open http://localhost:8000.

## Technical details

- **Designs:** serverless; containers on ECS and Aurora in one region; warm standby with Aurora Global Database; both regions live with EKS and DynamoDB global tables.
- **Choice:** the cheapest design that passes availability, outage length, data loss, region survival, budget and team size. If none passes, it picks the cheapest that meets the uptime and recovery checks, or failing that one missing the fewest of those, and lists the conflicts.
- **Numbers:** cost lines use rough list prices. Request-priced lines, Lambda included, take average traffic as a quarter of peak. Fargate and EKS are sized from peak. Availability and recovery times are assumptions in `core.py`.
- **Parser:** other wordings are missed or misread: "100%" uptime becomes 0%, and "grows 20%" an uptime target.
- **Model failures:** with no gateway set, or an error status from it, the summary is the template. A reply whose text is null makes the request fail.
- **Model request:** it sends no key and no model name, so it needs a gateway that accepts that. A visitor header passes on the forwarded or client address, unchecked.
- **Privacy:** the app has no database. With a gateway set, the model gap fill sends your brief to it.
- **Tests:** pytest covers briefs, the number check, compliance cost and the API.
- **Not included:** no cloud account is touched.
