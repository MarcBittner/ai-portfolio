# weekly-menu-retention-ranker

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://weekly-menu-retention-ranker-demo.tanglement.dev

![personalized menu beside the most popular menu](docs/screenshot.png)

A meal subscription keeps a customer when this week's menu shows them food they want. This ranks each subscriber's menu from their order history, checks the ranking on a week the model has not seen, and only calls it a win if a randomized test shows people staying. All dishes, subscribers and outcomes are invented.

## Try it

1. Press **Rank the menu**. The personalized top 8 sits beside the most popular top 8, with a reason for each pick. Green rows are dishes the subscriber then ordered.
2. Press **Run the offline evaluation** to compare random, most popular and personalized ranking on a later week.
3. Set **Subscribers per arm** to 200 and press **Run the retention test**: it says to keep running and how many it needs. Set 2500 and run again: it says to ship.
4. Under **A new subscriber with no history**, tick a few dishes and press **Rank my first menu**.

## Why it is built this way

- A better ranking score is not retention, so only the randomized test can say ship.
- Training stops before the tested week, so the score cannot peek at the answer.
- A cap on dishes per cuisine keeps one favourite from filling the top of the menu.
- The model's drivers are shown as associations; the experiment is the causal check.

## Technical details

- Python 3.11, FastAPI, scikit-learn, NumPy, one container, no database.
- `data.py` builds the dishes, weekly menus and subscribers with hidden tastes the ranker never reads; `ranker.py` is a logistic regression with NDCG@8 and recall; `retention.py` runs the two-arm test and the churn driver model.
- The simulator decides who stays from how many loved dishes reach the top 8, so the result shows the method, not a claim about any business.
- pytest covers the model beating popularity on an unseen week, no leakage, the cuisine cap, the ship decision and new subscribers.
- Not included: real data, model retraining or serving infrastructure.

```sh
docker build -t weekly-menu-retention-ranker . && docker run -p 8080:8080 weekly-menu-retention-ranker
```
