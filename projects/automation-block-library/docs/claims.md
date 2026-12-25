# Claims and how each was checked

- "Press **Reset sample data**, stay on the Sales tab and press **Run tests**. 3 of 4 checks pass: the workflow would answer a 30 percent discount on its own." | src/blocklib/engine.py:131 | live page in Chromium: "3 of 4 checks pass."
- "Limits and holds are plain code." | src/blocklib/engine.py:43 | execute() with "30%": held
- "Limit: other spellings are misread; "30 pct", "$12k" and "1,000%" are not held." | src/blocklib/engine.py:43 | execute() on the three sentences: none held
- "With commas taken out, a draft with a group of digits that is not in the policy, its id or the request is replaced by the policy text." | src/blocklib/engine.py:71 | pytest test_model_draft_with_invented_number_is_rejected (15 passed)
- "The model only words a reply." | src/blocklib/engine.py:60 | live page: a 10 percent request got a model draft
- "Publishing checks the draft again." | src/blocklib/engine.py:193 | live page: publish refused, then accepted; tests/test_engine.py publish gate
- "A failed search gets no reply." | src/blocklib/engine.py:124 | live page: outage request showed failed, no reply
- "**Health figures:** they cover up to the last 500 requests since the last restart or reset." | src/blocklib/engine.py:217 | read the code
- "Counts of requests and of answered, held, failed and model-drafted ones, an alert and recent requests" | src/blocklib/static/index.html:116 | read the code

## Not run

- "live page" results in this file come from the earlier session of this batch. In the later session the network refused the live address; a second reader checked the Try it steps on a local server, run over HTTP, without clicking the page.
- All Try it steps were run on the live address. The uvicorn command and the Terraform file were not run. venv, install and pytest were run on a copy.

## Pictures

- Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

- Nothing kept that could not be tried or read in the code.
