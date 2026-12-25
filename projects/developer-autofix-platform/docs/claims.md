# Claims

- "It scores 100 points and is overdue." | src/autofix/engine.py:52 | live demo step 1
- "Draft 2 passes all four gates." | src/autofix/gates.py:133 | live demo step 2
- "Six findings, merged from seven scanner results, highest score first" | src/autofix/engine.py:34 | autofix queue; live demo tiles
- "Up to 30 recent entries" | src/autofix/api.py:41 | read the code
- "A draft must pass four gates before a pull request." | src/autofix/engine.py:117 | tests/test_desk.py
- "A draft the scope gate fails is not run." | src/autofix/gates.py:139 | live demo step 4
- "Merging needs the owner's name." | src/autofix/engine.py:125 | live demo refusal of fix-agent
- "The score shows its points." | src/autofix/engine.py:52 | live demo detail
- "Priority: 65 points or more is P1, 45 or more is P2, the rest P3." | src/autofix/engine.py:75 | autofix queue
- "The owner has 14, 30 or 90 days." | src/autofix/engine.py:7 | read the code
- "Isolation: allowed for an overdue P1 finding that is not fixed." | src/autofix/engine.py:142 | tests/test_desk.py; live demo step 5
- "Running code: the Python tests execute recorded drafts that pass the scope gate." | src/autofix/gates.py:96 | read the code
- "The page and API have no way to submit code." | src/autofix/api.py:20 | read the routes
- "What leaves the app: the server makes no outside calls and uses no model." | src/autofix/api.py:1 | searched the code for network calls

## Not run

- The container build was not tried.

## Pictures

pending

## Unsure

none
