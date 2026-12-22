# portfolio-calc-etl-console

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://portfolio-calc-etl-console-demo.tanglement.dev

![month-end pipeline run with checks, results and largest trades](docs/screenshot.png)

A month-end portfolio rebalance is only useful if bad prices cannot slip into the trade list. This demo loads three data feeds, rejects bad rows with a reason, calculates target weights and trades, and proves the totals with checks. All securities and prices are invented.

## Try it
1. Press **1. Run a clean month-end feed**. Four stages show their row counts, all five checks pass, and the largest trades are listed.
2. Press **2. Run a feed with vendor errors**. Six of 61 price rows are rejected, above the 8% limit, so the run halts before loading.
3. Press **3. Same bad feed, halt threshold 15%**. The run completes and the rejected rows stay accounted for.
4. Press **4. Tighter 3% position cap**. The largest target weight drops to 3%.
5. Type `0.01` in the **Position cap** box and press **1. Run a clean month-end feed**. The configuration is refused: 60 securities at 1% cannot add up to 100%.

## Why it is built this way
- Stages, limits and the list of checks live in `pipeline.yaml`, so a reviewer can change behaviour without reading code.
- A feed with too many bad rows stops the run. That is cheaper than finding the error in a trade list.
- The engine is checked and not trusted: weights sum to one, none exceed the cap, and every price row is loaded or rejected.

## Technical details
- Python 3.11, FastAPI, pydantic, PyYAML, an in-memory SQLite staging table and one HTML page.
- `feeds.py` generates repeatable feeds; `engine.py` holds row rules, weighting, trades, tracking error and checks.
- The risk model is deliberately simple and is not investment advice.
- Tests (pytest) cover the engine, the configuration validator and the API.
- Not included: real market data, a scheduler, order placement, sign-in.

```sh
cd projects/portfolio-calc-etl-console && docker build -t portfolio-calc-etl-console . && docker run -p 8080:8080 portfolio-calc-etl-console
```
