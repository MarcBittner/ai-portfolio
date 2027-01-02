# Should the new car price model ship?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://price-model-ship-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![LightGBM](https://img.shields.io/badge/LightGBM-5c8a3a)
![statsmodels](https://img.shields.io/badge/statsmodels-4051b5)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

A new model that predicts what a used car will sell for can miss by less on average and still miss by more on one kind of car. For the engineer who answers for that model, this page compares the old and new versions on cars sold after both were trained, and says whether to ship.

**Live demo: [price-model-ship-check.demo.tanglement.ai](https://price-model-ship-check.demo.tanglement.ai)**

Made-up cars, sellers and prices.

![The decision and the table for eight kinds of car](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/price-model-ship-check/docs/screenshot.png)

## Try it

1. Press **Check the new version**. The answer is "Do not ship". Electric cars say **worse**: the usual miss went from 6.4% to 8.6%.
2. Press **electric car**. One sold car opens: both predictions, the paid price, and what moved each prediction.
3. Under **How the new version uses older sales**, choose **24 months, prices moved to today's level for each kind of car** and check again. All eight rows say **no worse**, and the answer is "Ship".
4. Read **Can this check be trusted?** under the table.

The second menu choice moves all prices by one level, and does not repair electric cars.

## What it does

| Part | What it does |
|---|---|
| Menu and button | Picks one of three trained versions and checks it |
| Decision line | Ship or do not ship, and which kinds decided it |
| Eight rows | Cars sold, old and new usual miss, and **no worse**, **worse** or **too few to tell** |
| One sold car | LightGBM contributions that multiply to the predicted price |
| Practice releases | The same rule on 60 releases with known answers |

Usual miss: the average distance between predicted and paid price, in percent of the paid price.

## Why it is built this way

- **Same cars, compared one by one.** SQL takes the difference of the two misses for each car and sums it by seller, because cars of one seller are alike.
- **"No worse" has to be shown.** The unfavorable end of the 95 percent range must be under half a point. A thin row says how many more sales would settle it, and never ships.
- **Two claims, two limits.** Shipping needs all eight rows to pass, so each is tested at the full level with no correction. Calling a row "worse" claims that at least one of eight got worse, and one could look so by chance. That needs 2.73 standard errors instead of 1.96. The same arithmetic is described [for medical trials](https://pmc.ncbi.nlm.nih.gov/articles/PMC6135538).
- **No look into the future.** The three choices were fixed, then tuned on sales of November 2 to 29, then trained on sales before November 30, 2026. Only then were the four test weeks read. Cars sold again later are left out of training.
- **The repair.** A Gamma model with a log link finds a price level for each kind and month. Old prices are moved to the latest level, then LightGBM learns from them. The largest gap to the true levels is 3.9% (pickups).

![One sold electric car and what moved each prediction](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/price-model-ship-check/docs/detail.png)

## The practice releases

| Set | Bad ones shipped by average alone | Bad ones shipped by this check | Good ones held back |
|---|---|---|---|
| 40 releases | 5 of 20 | 0 of 20 | 0 of 20 |
| 20 put away | 3 of 10 | 0 of 10 | 1 of 10 |

The one held back had more trees and too few diesel pickups to tell. Right answers were in `scripts/practice_truth.json` before the check ran. Before that, the "miles in kilometers" cases were made stronger, because at first some did no harm. The bad cases hurt by 0.97 points or more, the good ones by 0.25 or less, so cases near the limit are not tested.

## Who runs it this way

Public sources, each opened on January 1, 2027.

- [TensorFlow model validations](https://www.tensorflow.org/tfx/model_analysis/model_validations): gate a candidate by its change against a baseline model, with results kept for each slice of the data.
- [Rules of machine learning](https://developers.google.com/machine-learning/guides/rules-of-ml): measure the difference between models (rule 24), test on later data (33), and the easy launch is when no metric gets worse (39).
- [LightGBM parameters](https://lightgbm.readthedocs.io/en/latest/Parameters.html) and [Booster](https://lightgbm.readthedocs.io/en/latest/pythonapi/lightgbm.Booster.html): monotone limits, deterministic training, `pred_contrib`.
- [Used car price index](https://www.bls.gov/cpi/factsheets/used-cars-and-trucks.htm): prices are adjusted for depreciation before months are compared.
- [Used electric car prices](https://www.motor1.com/news/814090/used-evs-more-expensive-than-gas-cars-september-2026/): they rose far more than gasoline cars in a year, which is why one kind moves here. Our figures are invented.
- [Generalized linear models](https://www.statsmodels.org/stable/glm.html) in statsmodels.

## Architecture

```mermaid
flowchart LR
  M[market: made-up sales] --> F[features.sql]
  F --> T[training: GLM levels and LightGBM]
  T --> D[(results.sqlite)]
  B[Browser] --> A[FastAPI]
  A -->|SQL and the release rule| D
```

## Stack

| Layer | Choice |
|---|---|
| Page and API | Plain HTML and JavaScript, Python 3.11, FastAPI, uvicorn |
| Data | SQLite file kept in the repository |
| Training, beforehand | LightGBM, statsmodels, NumPy |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
pytest -q
PORT=8080 python -m shipcheck
```

`python -m scripts.build` trains again and empties the practice tables; `python -m scripts.practice` fills them.

## Technical details

- **Privacy and legal:** invented data, no sign-in, nothing a visitor does is stored, so no personal data is held.
- **Data:** 60,000 sales over 24 months and four weeks, 6,000 of them in the test weeks (denser, so each kind can be decided), 300 sellers.
- **Loss:** Huber on the log price, close to the median. LightGBM refuses one-way limits on miles and grade with its median loss.
- **Limits:** a car that got no sale has no price, so the model knows only cars that sold. Half a point is a chosen limit. The market is invented, so the repair is shown only for a market of this shape.
- **Every week:** add the newest four weeks of sales. Train both versions only on what came before them. Run the same check and keep its table.
- **Option not taken:** sale month as an input; trees cannot carry a trend past the last month they saw.
- **Left out:** shipping some kinds only, which means two models.
- **Ten times the size:** keep sums by seller per day, and run the same SQL in a warehouse.
