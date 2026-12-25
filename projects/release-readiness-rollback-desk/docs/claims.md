# Claims

- "**Code decides GO or NO-GO.**" | src/readiness/gate.py:29 | walked Not ready on the live address: NO-GO, 3 open
- "The model's review is shown beside the rules and cannot change the verdict." | src/readiness/api.py:73 | read review_plan(): returns rows only; /api/ship calls gate.assess
- "The limit: the rules match words, so a plan can name an element without meaning it." | src/readiness/gate.py:22 | read the patterns
- "**A model quote has to appear in the plan.**" | src/readiness/llm.py:72 | pytest; read parse_quotes
- "A quoted sentence that is not in the plan is not shown." | src/readiness/llm.py:87 | pytest
- "The limit: the check ignores capitals, spacing and some punctuation, and does not judge meaning." | src/readiness/llm.py:58 | live walk: "Something looks wrong" quoted and noted as not accepted
- "**The customer draft gets a digit check.**" | src/readiness/llm.py:109 | pytest
- "A draft whose digit groups do not match ones in the facts is replaced by the facts." | src/readiness/llm.py:109 | pytest; second reader with stubbed replies
- "The limit: the commit id counts as part of the facts, the draft may be trimmed at a full stop, and wrong words pass." | src/readiness/llm.py:107 | second reader with stubbed replies
- "**It runs with no model gateway.**" | src/readiness/llm.py:81 | pytest; python -m readiness.evaluate
- "Six invented releases, one clean and others with a problem to find" | src/readiness/data.py:37 | live walk: six buttons
- "Nine criteria, each with an owner and the evidence behind it" | src/readiness/gate.py:29 | live walk: nine rows
- "The verdict is NO-GO with 3 items open, each with an owner and a next step." | src/readiness/gate.py:57 | live walk

## Not run

- The six-release buttons "Crash loop under load" and the delivery and eval buttons were run live; all Try it steps were run on the live address.

## Pictures

- Pending.

## Unsure

- Nothing.
