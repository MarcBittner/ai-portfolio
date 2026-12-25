# Claims

- "A repair must pass the same checks as the old scraper." | src/fleet/agent.py:110 | live page: Harbor candidate 1 rejected, candidate 2 offered
- "The limit: the contract does not compare address values, and permits new today have no history to compare with." | src/fleet/scrape.py:86 | Python: rows with address replaced by the type passed; a changed new row passed
- "Values are compared with yesterday's run." | src/fleet/scrape.py:118 | evaluate: feecolumn caught 8 of 8; live page Mesa Ridge
- "A fee read as a job value has a normal shape, but yesterday's permits no longer match." | src/fleet/scrape.py:126 | Python: investigate mesa rejects both "Fee paid" candidates
- "A person merges." | src/fleet/api.py:123 | live page: Cedar Flats merged by button
- "The server refuses a merge with no proposal, or with one that stops passing." | src/fleet/api.py:128 | read the code; tests/test_fleet.py
- "A login wall goes to a person." | src/fleet/agent.py:127 | live page Lakeview: handed to a person
- "A page that loads with \"CAPTCHA\" or \"sign in\" on it gets no proposed change." | src/fleet/agent.py:127 | live page Lakeview
- "A model only suggests which column is which." | src/fleet/agent.py:66 | live page: "Model proposed a mapping"
- "A mapping that misses a field is discarded." | src/fleet/agent.py:83 | tests/test_fleet.py
- "A row selector, a selector and format for each field, and a delay between requests." | src/fleet/scrape.py:14 | read the code
- "State is lost on restart, and 300 sessions are kept." | src/fleet/api.py:19 | read the code

## Not run

- Docker image: not built.

## Pictures

- pending

## Unsure

- none
