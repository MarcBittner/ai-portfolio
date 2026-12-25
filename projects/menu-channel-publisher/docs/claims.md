# Claims checked

- "Publishing is a queued job." | src/menupub/worker.py:29 | live demo step 3: jobs listed with attempts
- "Bad data is not retried." | src/menupub/worker.py:52 | live demo step 3: menu board failed at attempt 1, marketplace retried once
- "Repeats are absorbed." | src/menupub/schema.sql:39 | pytest 10 passed, including a second publish and a repeated order id
- "The POS checks each order against the master menu." | src/menupub/rules.py:28 | live demo steps 1 and 5: price mismatch and sold out rejections
- "The model note gets a narrow check." | src/menupub/ai.py:17 | live demo step 2: note with its source line shown

## Not run

- git clone, the venv line and pip install -e: dependencies were installed into a separate environment. pytest passed against a local PostgreSQL, npm ci and npm run build passed on Node 20 in a copy of the folder, and python -m menupub answered on another port.

## Pictures

pending

## Unsure

- none
