# Claims checked

- "Code computes the score." | src/riskpipe/scoring.py:17 | live demo step 4: model category, points from the table
- "A model answer needs a quote from the page." | src/riskpipe/extract.py:37 | live demo step 5 eval: 6/6 gate cases; pytest 13 passed
- "A planted instruction adds risk points." | src/riskpipe/extract.py:10 | live demo step 4: reviewer_injection +20
- "A missing source blocks approval." | src/riskpipe/scoring.py:59 | live demo: sanctions_down and registry_down gave review for Harbor & Pine
- "After four failures the breaker opens and three calls are skipped." | src/riskpipe/reliability.py:15 | live demo step 3: 3 calls skipped
- "All five merchants, one after another, sharing one breaker" | src/riskpipe/pipeline.py:43 | live demo step 3: five rows, one breaker
- "Thresholds: below 25 is approve, 25 to 59 is review and 60 or more is decline." | src/riskpipe/scoring.py:7 | read in code; pytest 13 passed

## Not run

- git clone, the venv line and pip install -e as printed: the same steps were run with uv in a copy of the folder. pytest (13 passed), the evaluation and gunicorn on another port ran.

## Pictures

pending

## Unsure

- none
