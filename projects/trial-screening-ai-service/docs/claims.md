# Claims

- "The model fills fields; code decides." | src/tsas/screen.py:15 | screened the sample notes; decision follows the rule rows; parse_model keeps only the five field keys (src/tsas/extract.py:51)
- "The rules compare the values with fixed limits, and the model returns no verdict that is used." | src/tsas/screen.py:10 | live demo, injected note screened with AI: ineligible
- "A value needs a quote from the note." | src/tsas/extract.py:56 | grounded() run with a wrong number and an absent quote: both refused
- "A number is dropped unless its quote is in the note and contains that number." | src/tsas/extract.py:71 | grounded('egfr', 82, '82 year old') accepted, which is the stated limit
- "A missing value is not a pass." | src/tsas/screen.py:6 | missing-lab note screened: HbA1c review, needs-review
- "Enrolment is judged again on the server." | src/tsas/api.py:79 | confirm with blank name gave 403; kidney and missing-lab enrol gave 409
- "five sample notes, or your own text from 10 to 4000 characters." | src/tsas/api.py:23 | counted NOTES; limits read from the request model
- "If the AI call returns an HTTP error, or the reply is plain text, the patterns take over and the page says so." | src/tsas/extract.py:76 | stub gateway: HTTP 500 and prose reply both fell back
- "A readable reply with none of the five fields also falls back to patterns, but the page still says AI model." | src/tsas/extract.py:78 | read in code, not run against a live model
- "The list keeps the latest 200 and empties on restart." | src/tsas/api.py:87 | read in code
- "Entries in the audit list are chained with SHA-256, shortened to 16 characters." | src/tsas/api.py:85 | two confirms in tests/test_api.py chain
- "It reads any listed drug name as current use, even in \"stopped warfarin\"." | src/tsas/extract.py:36 | "Stopped warfarin in 2019" screened: ineligible
- "A blood thinner outside its list, next to the words \"No anticoagulants\", is read as none." | src/tsas/extract.py:40 | "Takes Eliquis. No anticoagulants." screened: eligible
- "One test fails today: it expects all five fields from the note that tries to override the rules, and that note states no blood thinner answer." | tests/test_core.py:9 | pytest -q: 1 failed, 8 passed

- "It cuts longer numbers short, so HbA1c 10.59 is read as 10.5." | src/tsas/extract.py:11 | by_patterns("HbA1c 10.59") gives 10.5

## Not run

Nothing: the Try it steps were walked on the live demo, the commands in a new virtual environment.

## Pictures

Pending.

## Unsure

Nothing kept.
