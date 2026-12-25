# Claims checked for README.md

- "The model picks a tool, code writes the answer." | src/figures/agent.py:46 | live samples; read
- "Current totals and per-estimate rates are compared with the grid." | src/figures/agent.py:143 | live drift: Parkside withheld; pytest drift test
- "The limit: other figures are not compared, such as the weighted average, line changes and a proposal's new total." | src/figures/agent.py:84 | read verify()
- "A change is only proposed." | src/figures/tools.py:133 | live Raise HVAC, approve: entry recorded
- "The five tools cover unit cost by trade, an estimate total, why a total changed, a check for old prices and missing scope, and a proposed price change." | src/figures/tools.py:7 | read SPECS
- "A total is direct cost plus 11% overhead and profit plus 3% contingency, each rounded down separately." | src/figures/registry.py:34 | pytest test_total_matches_grid_and_raw
- "Runs six fixed questions with keyword rules and reports whether the gate passes" | src/figures/evals.py:5 | live Run eval
- "the small model on the live demo has refused questions the rules handle." | src/figures/agent.py:77 | live: both Anything outdated or missing samples refused with the model on

## Not run

- docker build: no Docker daemon here. All five Try it steps were run on the live address with Chromium.

## Pictures

pending

## Unsure

none
