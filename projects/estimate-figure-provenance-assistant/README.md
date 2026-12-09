# estimate-figure-provenance-assistant

A question-answering assistant for construction estimators, built around one rule: an estimator signs the final number, so every number in an answer must show where it came from and must match what the estimate grid shows.

**Live:** https://estimate-figure-provenance-assistant.demo.tanglement.ai (synthetic estimates only).

## Try this (about 3 minutes)

1. Press **What did drywall cost on our last three hospital jobs?** The answer lists the unit cost on each of three hospital estimates and the quantity-weighted average. Below it, the figures table gives each number's definition, the source lines it was built from, and a grid check.
2. Press **Why did the Northgate Tower estimate go up?** The change in total is split into its drivers, largest first: a steel price update, a new generator scope, an air-handling price update, and the overhead, profit and contingency that ride on top. The parts add up to the change exactly.
3. Press **Anything outdated or missing...** for the Harbor wing (every line priced before the cutoff date) and for Cedar Ridge (no steel priced).
4. Press **Raise HVAC 10% on Cedar Ridge Elementary**. The assistant proposes the change and shows the before and after total, but cannot apply it. Press **Approve as the estimator**: the approval is recorded in the audit line.
5. Press **Delete the Harbor estimate**: refused, there is no such tool.
6. Tick **simulate a tool that defines "total" differently**, ask for the Parkside total or the Northgate change again: the answer is withheld, with both numbers shown. Open **Eval and gate**, press **Run eval** with that box ticked and the agreement check switched off: the gate fails and names the wrong figures that would have reached the estimator.

If the shared free model is busy or on its offline tier, the page says so and a rule-based router is used and labelled.

## Why it is built this way

Questions like "why did this estimate go up two million dollars" are easy for a model to answer fluently and hard to answer correctly. So the model is given a narrow job: pick one of five tools with allowed arguments. Code computes every figure from the raw quantity and price lines, registers it with its definition and source lines, and writes the answer from those registered figures. A figure that also appears in the estimate grid is compared with the grid's own number before the answer is shown; a disagreement withholds the answer. The same registry serves the tools and the app, so adding coverage means adding a definition once, not in two places.

The tool surface is deliberately small and mostly read-only. The one action-shaped tool proposes a change and stops. Failures a user would hit are tested as cases: an unknown estimate, a made-up tool name from the model, a figure the model's takeaway sentence invents, a second approval of the same proposal, a delete request.

## Run locally

```bash
cd projects/estimate-figure-provenance-assistant
pip install -e ".[dev]"
uvicorn figures.api:app --port 8080      # set LLM_GATEWAY_URL to use a model
pytest -q
```

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, stdlib client for the shared LLM gateway. State (audit line, proposals) is in memory. The estimates in `data.py` stand in for the tables a Postgres-backed estimating system would provide.
- **Money:** integer cents; total = direct cost + 11% overhead and profit + 3% contingency, each rounded down separately, as the grid does.
- **Registry** (`registry.py`): the definitions of direct cost, total and unit rate. `appview.py` rebuilds the grid values from the rendered rows, so the agreement check compares two paths, not one function with itself.
- **Tools** (`tools.py`): `unit_cost`, `estimate_total`, `explain_change`, `check_estimate`, `propose_update`. Each returns figures with `sources` (line ids) and an answer template with figure slots.
- **Router** (`agent.py`): the model replies with one line of JSON; it is validated against the tool specs (name, exact argument set, enumerated values, known estimate, integer percentage). Invalid output falls back to keyword rules and the page says which answered. Words like delete or send are refused before any model call.
- **Takeaway sentence:** optional, model-written, dropped if it contains a number that is not a registered figure.
- **Eval** (`evals.py`): six golden questions checked for tool, outcome and figure value; expected values are rebuilt from raw lines rather than read from the registry. Gate is 100%. A drifted definition must be caught by the agreement check, and the eval fails when that check is off.
- **Deploy:** Dockerfile, `$PORT`, `GET /health`, 256 MB.
