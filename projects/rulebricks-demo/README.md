# rulebricks-demo: discount rules with a backtest

![Python](https://img.shields.io/badge/Python-3.11-3776ab?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Pydantic-009688?logo=fastapi&logoColor=white)
![Vue](https://img.shields.io/badge/Vue-3-42b883?logo=vuedotjs&logoColor=white)
![Vite](https://img.shields.io/badge/build-Vite-646cff?logo=vite&logoColor=fff)

Independent portfolio demo built for Rulebricks; not affiliated with Rulebricks and not their product.

A decision table for a fictional retailer, Ridgeline Outfitters, that is edited, tested, backtested and published before a change goes live. All orders, customers, cases and versions are synthetic.

**Live (after deploy):** https://rulebricks-demo.demo.tanglement.ai

## Try this (about 3 minutes)

1. On **Decision table**, press a sample order in the Evaluate panel: JSON in, outcome out, the matched row highlighted, and the server's evaluation time.
2. Press "raise row 6 to 14%" (or edit any discount, total range or approval flag yourself).
3. On **Version impact**, press Backtest: 5,000 synthetic past orders replay through live v3 and the draft; you get flipped decisions, the revenue delta, the flipped-order list and the v3 to v4 diff.
4. On **Tests and publish**, press Publish. The changed row breaks saved case "Gold, $750, east", so the publish is blocked and names row 6. Accept the new outcome (or put the row back) and publish again.
5. Call the published `POST /decisions/discounts/v4` from the page, or copy the curl or Python snippet.
6. Back on **Decision table**, Ask: "give gold customers 12% over $500". Code rejects it, naming the two rows it overlaps. "give gold customers 12% over $1,000" is accepted.

Where AI is used: nowhere on this path. The Ask box defaults to a rules parser labelled "Rules engine (no model)". Ticking the model box sends the request to the model gateway (`LLM_GATEWAY_URL`) to propose the same row, with an 8 second timeout and a plain message on failure. A model's proposal is never applied directly: tested code checks every proposal for overlap and gap, and tested code evaluates every decision.

## Why this fits Rulebricks

Rulebricks lets a customer model business rules in a no-code decision table, publish it as an API endpoint and check a change with version comparison, test management and impact analysis (live, historical and what-if backtests) before it goes live. The founding engineer role asks for a no-code editor experience, Vue.js and Python, and for making decision logic powerful but usable by the customer alone. This demo builds that loop on a small scale:

- **A decision table you can edit.** Rows map customer tier, order total, region and promo code to a discount and an approval flag, and each row shows the expression it compiles to.
- **Impact before publish.** Backtest replays 5,000 orders through two versions and lists every flipped decision with its revenue effect.
- **Tests as a gate.** Eight saved cases run on Publish; a failing one blocks it and names the row that produced the wrong outcome.
- **A versioned endpoint.** A published version answers `POST /decisions/discounts/v<N>`.
- **Plain English proposes, code decides.** The Ask box turns a request into one row and proves it leaves no overlap and no gap before you can accept it.

The Vue front end is a learning build: Vue 3 with the Composition API, written for this demo. The README claims no production Vue experience; the build is the proof of how fast the stack can be picked up.

## Technical details

- **Backend:** Python 3.11, FastAPI, Pydantic. State is in memory, per visitor session (`x-session` header), and resets on demand or when the process restarts.
- **Row conditions:** each row is structured data (sets of tier, region and promo, plus a total range). It compiles to an expression string that a whitelisted AST evaluator, the safe-evaluator pattern from the portfolio's agent-sandbox, turns into a closure. No `eval`, no calls, no attribute access, first matching row wins.
- **Table check:** `analyze` evaluates every combination of tier, region and promo at each total boundary and reports any input matched by two rows (overlap) or none (gap).
- **Ask validation:** `ask.validate` finds the rows a proposal intersects, then either fills an uncovered area, replaces a row with identical conditions, or carves the proposal out of the single row that contains it. Anything that spans several rows, or that leaves an overlap or gap, is rejected before Accept.
- **Backtest:** 5,000 orders from a seeded generator; the result carries base and candidate revenue, the top 100 flips by revenue change, a per-row breakdown and the version diff.
- **Front end:** Vue 3, TypeScript, Vite in `web/`; `vue-tsc` for types, vitest for the formatters and snippets.
- **Seed:** 12 rows, 5,000 orders, 8 cases, 4 versions (v1 to v3 published, v4 a draft).

Run it:

```
pip install -e '.[dev]' && pytest
cd web && npm install && npm run build && cd ..
PYTHONPATH=src uvicorn rulebricks_demo.api:app --port 8080
```

Deploy contract: see `DEPLOY.md` in the repository root. Image is arm64-buildable, non-root, listens on `$PORT`, `GET /health` returns 200, and it runs on a read-only root filesystem.
