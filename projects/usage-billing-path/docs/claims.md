# Claims

- "The check and the charge are one step." | src/billpath/gate.lua:1 | live demo, team limit refused a request
- "They run in a single Redis script, so two requests cannot both spend the last dollar." | src/billpath/gate.lua:4 | read in code
- "A repeat does not bill twice." | src/billpath/gate.lua:4 | live demo, Send same request again charged $0.00
- "The gate remembers a request ID for a day and the ledger is keyed on it." | src/billpath/gate.lua:30 | read in code
- "A lost record can be found." | src/billpath/core.py:188 | live demo, Lose a usage event then Run reconciliation
- "Limit: the queue is trimmed at about 5000 events." | src/billpath/gate.lua:25 | read in code
- "Money is whole millionths of a dollar." | src/billpath/core.py:13 | invoice shows micro amounts
- "Three customers on three plans, four products and their teams are written in `core.py`." | src/billpath/core.py:15 | counted
- "3 credits asked, 10 billed (the minimum)." | src/billpath/gate.lua:18 | live demo invoice line 10 credits

- "Press **Send request**: allowed, charged $0.048." | src/billpath/gate.lua:19 | live demo: 200, charged $0.048
- "Set **Team** to research, **Product** to LLM gateway and **Quantity** to 2000000, then press **Send request**: refused, over this team's spend limit." | src/billpath/core.py:30 | live demo: 402, over the team limit

## Not run

`pip install`, `pytest` and `python -m billpath` were not run here: no PostgreSQL or Redis server on this machine. The Try it steps were walked on the live demo.

## Pictures

Pending.

## Unsure

Nothing kept.
