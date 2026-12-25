# Claims, for the reviewer

- "**A real model never changes a finding.**" | src/vendorpipe/api.py:175 | read real_model(): returns a dict, writes nothing to the session; live: reply shown in a note beside the table
- "**A real reply is checked before it passes.**" | src/vendorpipe/assess.py:56 | read validate(); live reply passed both checks; tests of quote checking pass
- "**The budget is checked before a stand-in call.**" | src/vendorpipe/gateway.py:68 | live with $0.001: two answered, four "Not run"
- "**A weaker pipeline is blocked.**" | src/vendorpipe/evals.py:33 | live: skip OCR 5 of 6 blocked; 80-character chunks 2 of 6 blocked
- "Six questions, each with a status, any quoted words and a cost" | src/vendorpipe/assess.py:27 | live page

## Not run
- Locally Tesseract is not installed: 4 of 11 tests were skipped, 7 passed. The scanned letter was checked on the live page only.
- The Docker image was not built.

## Pictures
- pending

## Unsure
- none
