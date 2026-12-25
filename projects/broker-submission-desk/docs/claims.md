# Claims

- "A value only the model found is not accepted by itself." | src/submission_desk/extract.py:148 | pytest test_model_only_value_goes_to_review.
- "A model claim needs support in the document." | src/submission_desk/extract.py:104 | pytest test_model_claims_need_a_real_supporting_quote.
- "A draft is checked for dollar amounts, the recommended carrier and a "recommend" before another carrier, and replaced if it fails." | src/submission_desk/quotes.py:57 | check_note() in pytest.
- "It works without a model gateway." | src/submission_desk/extract.py:157 | pytest test_eval_gate_and_api with no gateway.
- "Gaps in quotes are computed in code." | src/submission_desk/quotes.py:24 | Live Compare three quotes.
- "The limit: they miss phrasings such as "four and a half million", and a broken gateway reply can fail the request." | src/submission_desk/data.py:55 | Live eval: revenue missed on the machine shop document.
- "Input: plain text of up to 3000 characters." | src/submission_desk/api.py:16 | Read ExtractIn.

## Not run

- uvicorn command: the app was driven by tests, functions and the live page.

## Pictures

- Pending.

## Unsure

- Nothing.
