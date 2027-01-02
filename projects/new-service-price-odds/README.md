# New research service price odds

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://new-service-price-odds-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A new research service has no sales history, yet its leader must bring one price to Monday's meeting. For each price, this page shows the chance of reaching the quarter's $150,000 and what is left after delivery.

**Live demo: [new-service-price-odds-demo.tanglement.dev](https://new-service-price-odds-demo.tanglement.dev)**

All buyers, prices, hours and targets are made up. The forecast is arithmetic that can be checked; no model is called.

![The result for one price, with the chance and the five prices side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/new-service-price-odds/docs/screenshot.png)

## Try it

1. Keep **$30,000** and press **Work out the quarter**. You see "At $30,000 the chance of reaching $150,000 is 55 %." and, below it, 19 % if every chance is a third lower.
2. Read **What holds this price back**. Here it is buyers: 10 of 24 said no, mostly software firms.
3. Choose **$18,000** and press **Work out the quarter**. All 24 buyers are in, yet the chance is under 1 %. Now the expert's hours hold it back.
4. Open **The 24 buyers at this price** to see who is in and why. **Copy the plan** gives a short text for the operating chief.

## What it does

| Part | What it does |
|---|---|
| Price buttons | Set the Standard price. Quick costs 0.6 times that, Deep 1.8 times |
| Large line and bar | Chance of $150,000 from studies finished in 13 weeks |
| Three amounts | Average money delivered, waiting, and left after costs and expert pay |
| What holds this price back | Buyers or hours, chosen by the numbers |
| Five prices | All five side by side, best of each marked |
| Buyers fold-out | Each buyer, the assumptions, the limits, **Copy the plan** |
| Show me around | Four-step tour. **Reset sample data** returns to the first visit |

## Who runs it this way

- Asking each buyer "would you buy at this price?" up a ladder of prices is a known method: [Conjointly](https://conjointly.com/products/gabor-granger/) sells it and warns that people overstate what they will buy. [SurveyMonkey](https://www.surveymonkey.com/learn/product-development/gabor-granger/) asks for at least 100 answers per group.
- The usual sales forecast is amount times probability, as [HubSpot describes it](https://knowledge.hubspot.com/forecast/set-up-the-forecast-tool).
- These pages did not open from the build machine. The lines above rest on search result excerpts.
- The expert's hours, the chances by stage and the $150,000 target are our own assumptions. No source above backs them.

## Why it is built this way

- **A chance, not only a sum.** The weighted pipeline (each sale times its chance) is a fair average. It does not say how likely the target is. The page shows both.
- **The expert's time is in the forecast.** One expert has 32 hours a week. Studies are served in the order buyers decide, so an early yes pushes later ones back.
- **Every way, not a sample.** The code joins equal states (expert free at, delivered, waiting, cost) to cover all 16,777,216 ways 24 answers can fall.
- **A weaker case is always shown,** with every chance a third lower.

Tests, each on its own:

- 15 cases (three sets of 12 buyers, five prices) match a slow program that tries all 4,096 ways, within one part in a billion.
- For all 24 buyers at each price, 200,000 seeded random quarters land within four standard errors.
- Probabilities add up to 1. Delivered plus waiting equals the weighted pipeline to the cent.
- A second expert never lowers the chance. Zero hours deliver nothing.
- Ending at hour 416 counts; an hour later does not. A price equal to the highest yes counts as in.

![The 24 buyers at one price, each in or out with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/new-service-price-odds/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page] -->|price| A[api.py]
  A --> R[report.py: words]
  R --> E[engine.py: exact chance]
  E --> D[buyers.py]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn |
| Calculation | Python standard library |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/new-service-price-odds
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn price_odds.api:app --app-dir src --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the only input is one of five prices. Nothing is stored or sent on.
- **Limits:** 24 talks are leads, not a survey. People say yes more easily than they pay. Answers are treated as independent. A buyer above its highest price counts as no.
- **Data:** `buyers.py` holds 24 made-up companies in three groups of eight.
- **Assumption:** the expert starts the week after a yes, or when the last study is done. Time in the field runs from that start.
- **Left out:** sliders for chances or hours, buyer editing, proposals, mail, sign-in.
- **Main choice:** exact calculation, not random simulation: the same press gives the same figure.
- **At ten times the size:** many more states; simulation with an error margin would replace the exact table.
- **People's data:** none is held. Real buyer answers would be personal data and would need a lawful basis and a deletion date.
