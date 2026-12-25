# Claims

- "Code picks the governing document." | src/ictrag/terms.py:113 | live: Rent escalator history
- "A model reply counts as an answer only after six checks." | src/ictrag/ask.py:23 | live: answer with six passes; three wrong answers blocked
- "Patterns cover email addresses, common US phone formats, account numbers written one set way and one fictional landowner name, and the page shows the masked prompt." | src/ictrag/redact.py:5 | read redact.py
- "A wrong answer in a class, or fewer right than the saved baseline, fails the gate." | src/ictrag/evalrun.py:46 | live: newest-file change failed two classes; python -m ictrag.evalrun passed
- "the 20 questions test the rules, not the model, and were written with them." | src/ictrag/evalrun.py:33 | read run(): route then resolve
- "The project moves from past its offtake deadline to 90 days ahead." | src/ictrag/risk.py:1 | live: -15 days margin, then 90 days
- "Value and source for each term, with the older versions" | src/ictrag/terms.py:113 | live table
- "This app reads ten project PDFs" | src/ictrag/ingest.py:73 | ten PDFs in src/ictrag/data
- "When a page matches, the question and up to two retrieved pages go to the model after masking, with a visitor id taken from the request." | src/ictrag/ask.py:54 | read ask(): k=2
- "Limits: a question is 3 to 300 characters." | src/ictrag/api.py:32 | read Question

## Run

evalrun passed its gate and pytest -q: 15 passed. Try it steps 1 to 5 run on the live address with a headless browser.

## Not run

- uvicorn on port 8080 was not run here; tests use the test client.
- tesseract is not installed here, so the saved scan text was used locally.

## Pictures

Pending, added by script: docs/main.webp, docs/after.webp.

## Unsure

None.
