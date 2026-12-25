# Claims

- "Code decides the findings and fixes." | src/sdbase/llm.py:35 | local and live run without typing anything to a model
- "Rules, fixes and the probe's path are plain functions." | src/sdbase/guard.py:50 | read rules.py, fixes.py, guard.py
- "Model text is dropped if it holds a run of digits not found in the facts." | src/sdbase/llm.py:35 | read grounded(); tests passed
- "Notes outside the probe are also dropped for words such as \"has been\"." | src/sdbase/api.py:148 | read the probe call, which passes strict_claims=False
- "The limit: with Ask with the model, the model writes the reply to the teacher, and a wrong answer that reuses numbers from the facts can pass." | src/sdbase/api.py:146 | read the probe call and grounded()
- "Each fix is tested on a copy." | src/sdbase/fixes.py:1 | live: each option showed cleared or not
- "The limit: the number of services and districts a fix would disrupt is written in the code." | src/sdbase/fixes.py:75 | read options()
- "A blocked fix cannot be approved." | src/sdbase/actions.py:42 | live: delete refused
- "The gate allows at most one service and one district disrupted, and the change must be reversible." | src/sdbase/fixes.py:13 | live: "touches 2 districts (limit 1)"
- "The limit: the approver is typed text and nobody is signed in." | src/sdbase/actions.py:44 | live: empty name refused
- "Flagged comments can be withheld." | src/sdbase/guard.py:50 | tests passed; read run()
- "A scanner of patterns marks suspect text, and with the guardrail set to block it is left out." | src/sdbase/guard.py:10 | read PATTERNS and run(); tests passed

## Not run

- `uvicorn` on port 8060, and the live approval of step 4: approval was run in the tests, and live only the refusals were.
- The model gateway, Terraform and the Docker image build.

## Pictures

Pending; a script adds them.

## Unsure

None.
