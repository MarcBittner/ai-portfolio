# Claims

- "Code decides each result." | src/proof/measure.py:41 | python -m proof.evaluate 12/12; live grades matched the eval labels
- "Downtime needs two of three probe regions." | src/proof/measure.py:10 | live quiet month: one-probe event "seen from 1 of 3 probe regions; downtime needs 2"
- "An old or unchecked restore test is not proof." | src/proof/measure.py:62 | live "Perfect uptime" month: both recovery results not proven
- "A model draft must pass a check." | src/proof/report.py:34 | evaluate refused four bad drafts; report.problems("Part search and data pipeline freshness had no problems.") returned nothing, so the limit is stated
- "Four made-up months" | src/proof/world.py:32 | counted MONTHS
- "P50, P95 and P99 for four operations" | src/proof/world.py:14 | counted latency limits; live latency table
- "Availability: a 30-day month and a 99.9% target, which allows 43.2 minutes of downtime." | src/proof/world.py:6 | live headline "0 of 43.2 allowed downtime minutes used"
- "The percentage is cut to three decimals, not rounded up." | src/proof/measure.py:33 | live added outage: 99.877%

## Not run

- None of the Try it steps. All were run on the live address on 2026-12-25. The live model was unreachable then, so the report seen was code-written; the draft path is covered by pytest.

## Pictures

pending

## Unsure

none
