# Claims

- "Code does the arithmetic." | src/payapp/recon.py:101 | browser run on clean sample: due 88,807.50 computed by code; editing Current payment due still gave APPROVE
- "The model picks only from a short list." | src/payapp/mapping.py:68 | read mapping.py; tests/test_core.py ran, 25 passed
- "Some summary amounts are compared." | src/payapp/narrate.py:35 | ran narrate.check_text: "$5." rejected, "5 million dollars", "eighty thousand dollars" and (second reader) "$ 999" pass
- "Release over a blocking finding needs a reason." | src/payapp/api.py:78 | browser: billing sample release refused without reason, released with one, marked override
- "Amounts such as $12,000.00 are compared with the computed figures and the amounts in the findings; an unknown one brings a template instead." | src/payapp/narrate.py:10 | ran check_text on samples
- "Six findings show, each saying where it was found." | src/payapp/build.py:152 | browser run: Findings (6)
- "A code outside that list is not used." | src/payapp/mapping.py:74 | second reader, stub gateway
- "When budget lines score close, the model gets up to three candidates." | src/payapp/mapping.py:54 | second reader, inputs tying four lines
- "It must be 15 characters or more." | src/payapp/api.py:78 | read; browser release with a longer reason
- "Limits: after 200 stored results the result ids start to repeat." | src/payapp/api.py:61 | read: id is len(RESULTS)+1 and the oldest is popped above 200

## Not run

- `pip install -e ".[dev]"` as printed: dependencies were installed with uv, and the app, tests and eval were run with PYTHONPATH=src.
- Live demo: none, the project is listed in scripts/not-live-demos.txt. Steps were run on a local copy with no model.
- Model answers: no gateway was available.

## Pictures

pending

## Unsure

none
