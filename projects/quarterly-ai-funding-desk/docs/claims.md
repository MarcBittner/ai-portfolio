# Claims in the README

- "The plan is made without a model." | src/fundingdesk/engine.py:439 | the module and POST /api/plan import and call no model code; read, and run with no gateway set
- "The desk funds 5 of 14 asks, and $1,008,306 a year of their benefit stands up." | src/fundingdesk/engine.py:103 | by hand: 433,306 (62,000 h x 32% x 70% x $48 x 65%, rounded) + 265,000 + 310,000 = 1,008,306; a separate script that tried each set chose the same 5
- "Sponsors claim $9,850,000 for all 14." | src/fundingdesk/sample.py:22 | the claims in sample.py added up
- "The box also shows how to break only one, and that this costs $31,714 in the first year." | src/fundingdesk/engine.py:552 | best plan 231,714 less 200,000 for the plan that keeps the other promises
- "No plan fits: security review is 13 days short." | src/fundingdesk/engine.py:478 | days 13 + 2 + 10 + 12 + 6 = 43 against 30
