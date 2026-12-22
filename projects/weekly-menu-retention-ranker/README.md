# Weekly menu retention ranker

![ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)

A meal subscription keeps a customer when this week's menu shows them food they want. This ranks each subscriber's weekly menu from their order history, checks the ranking on a week the model has not seen, and only calls it a retention win if a randomized test says so.

**Live:** https://weekly-menu-retention-ranker-demo.tanglement.dev · all dishes, subscribers and outcomes are invented.

## Try it (about three minutes)

1. **This week's menu.** Press "Rank the menu". The personalized top 8 sits beside the most-popular top 8, with the reason for each pick. Green rows are dishes the subscriber then ordered.
2. **Offline evaluation.** Press "Run the offline evaluation" to compare random, most-popular and personalized ranking on a later week, and to see what the model weighs.
3. **Retention test.** Run it with 200 subscribers per arm, then 2500. The small test usually cannot tell, and says how many subscribers it needs; the large one can.
4. **New subscriber.** Pick a few dishes and get a first-week menu without any order history.

## Why it is built this way

- **Ranking scores are not retention.** A better NDCG only earns a ship decision when the randomized test shows subscribers staying.
- **No leakage.** Training stops before the tested week.
- **Variety is a product rule.** A cap on dishes per cuisine keeps the top of the menu from collapsing to one favourite.
- **Honest about drivers.** The odds ratios are associations; the experiment is the causal check.

## Technical details

- Python 3.11, FastAPI, scikit-learn, NumPy; one container, no database.
- `data.py` builds the dish catalogue, eight rotating weekly menus and subscribers with hidden taste vectors the ranker never reads.
- `ranker.py` is a logistic regression over history affinity (cuisine, protein, diet tags, spice, repeat, popularity), with NDCG@8 and recall on a held-out week.
- `retention.py` runs the two-arm test (two-proportion p-value, 95% interval, sample size for a 4-point lift at 80% power) and fits the churn-driver model. Its simulator decides who stays from how many loved dishes appear in the top 8, so the result shows the method, not a claim about any real business.
- Run: `pip install -e .[dev] && uvicorn menurank.api:app --app-dir src`; tests: `pytest`.
