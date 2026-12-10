# index-methodology-chat

![index-methodology-chat](docs/screenshot.png)

You describe an investment idea in plain words. A model turns each message into a proposed change to the rules of an index, code checks every rule, a backtest scores the result, and each change is saved as a new version you can compare or restore.

The point of the project is the loop a person goes through with an AI when they build an index: say what you believe, see how it was turned into rules, look at what those rules would have done, change one thing, and see exactly what moved. The model helps with the conversation. It never decides who is in the index, at what weight, or what the numbers are.

**Live:** https://index-methodology-chat.demo.tanglement.ai. Every company and price is invented. This is not investment advice.

## Try this (about 3 minutes)

1. Press **1. Thesis**, then **Send**. Version 1 appears with its rulebook, a five-year backtest against an equal-weight baseline, and the companies it holds with the reason each one is in.
2. Press **2. Weighting**, then **Send**. Version 2 lists exactly which rules changed and how return, volatility, worst drop and turnover moved.
3. Press **3. Widen**, then **Send**. A theme is added and a size screen removes the smallest companies.
4. Press **4. Hindsight**, then **Send**. Code refuses it before any model call: keeping past winners after the fact would flatter the backtest.
5. In **Versions**, press **Restore** on version 1. It comes back as version 4 with the same fingerprint; nothing in the history is rewritten.

Each answer says who produced it: the model (with code checks listed underneath), or the keyword rules when no model is available.

## Why it is built this way

- **The methodology is data, not prose.** Themes, exclusions, a size screen, how many companies, how to weight them, a per-company cap and a rebalance schedule. The rulebook on the page is written from that data, so it cannot drift from what the backtest ran.
- **The model proposes a patch; code applies it.** Unknown fields, unknown themes and out-of-range values are rejected or clamped and listed on the page. If the message says "no oil" and the model adds oil anyway, code keeps it out.
- **The model is not allowed to quote numbers.** If its one-sentence reply contains a number it was not given, the sentence is dropped and the page says so. Every figure comes from the backtest.
- **No look-ahead.** Size and momentum are measured as of each rebalance date. Requests that choose companies by how they did afterwards are refused, with the honest alternative named.
- **Versions are immutable.** Each has a fingerprint of its rules. Restoring an old version adds a new one, so the history always shows what was run and why.
- **Deterministic numbers.** The same rules give the same backtest every time, so a change in the numbers is always caused by a change in the rules.

## Run it

```bash
pip install -e .[dev]
uvicorn index_chat.api:app --app-dir src --port 8080          # keyword rules only
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn index_chat.api:app --app-dir src --port 8080
pytest -q && ruff check src tests
```

## Technical details

Python 3.11, FastAPI, one page of plain HTML and JavaScript. The model is reached through an OpenAI-style chat endpoint on the shared gateway; with none configured the keyword rules answer and the page says so.

| File | What it holds |
|---|---|
| `src/index_chat/data.py` | 27 invented companies in 10 themes and a seeded 60-month price history |
| `src/index_chat/methodology.py` | the rules as a frozen dataclass, limits, point-in-time selection, capped weights, diff, rulebook |
| `src/index_chat/agent.py` | refusals, the model prompt, the keyword fallback, patch validation |
| `src/index_chat/backtest.py` | monthly backtest with drift between rebalances, metrics, equal-weight baseline |
| `src/index_chat/api.py` | sessions, versions, restore |

**Backtest.** Starts at 1000 after a 12-month warm-up so momentum has data. Weights drift with prices between rebalances; turnover is half the sum of weight changes at each rebalance. If the cap leaves weight unplaced (fewer companies than 100 divided by the cap), it is held as cash at zero return. Sums use `math.fsum` so results match across Python versions.

**Limits.** Sessions live in memory and are lost on restart. Prices are synthetic monthly closes with no dividends, fees, spreads or corporate actions. Market cap is scaled from one figure by price, so share count changes are ignored. A real system would store methodologies and runs in a database, attach the data snapshot to each version, and add costs and liquidity screens.
