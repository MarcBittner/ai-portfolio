# Claims

- "A model value is searched for in the document." | src/payerlive/reader.py:105 | pytest test_model_values_must_be_in_the_document
- "Sending follows a reviewer action." | src/payerlive/main.py:194 | live: send of PA-7001 gave 422, retry 201
- "A change to the reading rules is scored before release." | src/payerlive/main.py:85 | live: v3 blocked at 92.9%, v2 released at 100%
- "The model is optional." | src/payerlive/reader.py:90 | pytest: no model configured gives 424
- "Release is refused under 95% of fields right, or if a field does worse than the rules in use." | src/payerlive/main.py:17 | live v3 blocked for both reasons
- "Limit: the test set is the six queued documents, and a reviewer's correction changes the expected answer until the request is read again." | src/payerlive/documents.py:1 | live: six requests in the queue
- "Sessions: a cookie keeps each visitor's queue apart. At most 300 are kept, and a restart clears them." | src/payerlive/main.py:18 | read state_of
- "Sample box: text is cut at 3000 characters and not stored." | src/payerlive/main.py:19 | read try_text

## Not run

- Try it step 5: the Download link was seen on the page, not clicked.
- `pip install` and `uvicorn` as printed: not run here. `npm ci` and `npm run build` ran; pytest ran with PYTHONPATH=src, 8 passed.
- Model reading: no gateway was called.

## Pictures

pending

## Unsure

none
