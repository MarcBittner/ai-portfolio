# Weekly menu ranking for a meal subscription

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://weekly-menu-retention-ranker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)

A meal subscription keeps a customer when this week's menu shows food they want. This app
ranks each subscriber's menu from their order history, checks the ranking on a later week,
and then asks whether it keeps more people.

**Live demo: [weekly-menu-retention-ranker.demo.tanglement.ai](https://weekly-menu-retention-ranker.demo.tanglement.ai)**

All dishes, subscribers, orders and outcomes are invented.

![A personalised top 8 beside the most popular top 8](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/weekly-menu-retention-ranker/docs/main.webp)

## Try it

1. Press **Rank the menu**. The personalised top 8 sits beside the most popular top 8, with a reason for each personalised pick. Green rows are dishes the subscriber then ordered.
2. Press **Run the offline evaluation** to compare random, most popular and personalised ranking on week 8.
3. On a freshly loaded page, keep **Subscribers per arm** at 200 and press **Run the retention test**: it says to keep running. Set 2500 and press again: it says to ship.
4. Under "A new subscriber with no history", tick a few dishes and press **Rank my first menu**.

## What it does

| Part | What it does |
|---|---|
| This week's menu for one subscriber | Ranks the menu, with a cap on dishes per cuisine |
| Is the ranking better on a week it has not seen? | Two ranking scores for three rankers, model weights and retention drivers |
| Does it keep subscribers? | A simulated two-group test with a verdict: ship, keep running or do not ship |
| A new subscriber with no history | Ranks a first menu from up to six dishes ticked at signup |

## Why it is built this way

- **The verdict on shipping comes from the split test.** Ranking scores do not decide it. The limit: a small group can say ship by chance.
- **The tested week is held out from the ranker.** Its orders are left out of training and of the history used to score it. This holds for the simulated menus here, not for real data.
- **The personalised list caps dishes per cuisine.** The limit: the scores and the retention test use the ranking without the cap.
- **Reasons and drivers are associations.** Neither is proof of why someone orders.

![The retention test result and verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/weekly-menu-retention-ranker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Invented dishes, menus, orders] --> R[Logistic regression ranker]
  R --> M[Ranked menu]
  R --> E[Offline evaluation]
  R --> T[Simulated retention test]
  M --> P[One web page]
  E --> P
  T --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, uvicorn |
| Ranking | scikit-learn, NumPy |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/weekly-menu-retention-ranker
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn menurank.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Data:** built from a fixed seed, with 5,000 subscribers, 36 dishes on each weekly menu and 8 weeks. Subscriber tastes are hidden from the ranker.
- **Model:** a logistic regression on six features. The reported scores are NDCG@8 and recall in the top 8.
- **Retention:** the simulator decides who stays partly from how many liked dishes reach the top 8. The result shows the method, not a claim about any business.
- **Verdict:** ship needs p below 0.05 and a higher rate. Otherwise the group size is compared with what a 4-point lift would need.
- **Privacy:** no sign-in and no real people.
- **Not included:** real data, retraining on a schedule or serving infrastructure.
