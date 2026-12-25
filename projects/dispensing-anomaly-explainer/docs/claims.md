# Claims

- "Four flagged cases with figures, explanation, a test box and a decision, and one contrast case where no rule fired" | src/dispex/static/index.html:52 | live page: four cases and RN-117
- "Rules flag the cases." | src/dispex/rules.py:50 | pytest: 6 passed, including test_rules_flag_the_planted_patterns_and_nothing_else
- "A model reply is checked before it is shown." | src/dispex/explain.py:98 | pytest test_checker passed; python -m dispex.evals: Gate PASS
- "The check reads numbers, not meaning." | src/dispex/explain.py:86 | read
- "A person decides." | src/dispex/api.py:109 | pytest test_api_without_gateway passed
- "The four rules and the SQL that counts the figures" | src/dispex/api.py:130 | read
- "the audit log keeps the last 100 entries in memory" | src/dispex/api.py:36 | read

## Not run

- The Docker image was not built.

## Pictures

- docs/main.webp: pending
- docs/after.webp: pending

## Unsure

- Nothing.
