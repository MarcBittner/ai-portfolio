# Claims

- "Seventeen terms in five groups" | src/dmemo/terms.py:34 | live page: 12 of 17 established, five group rows
- "A scanned page of the second amendment opens" | src/dmemo/static/index.html:159 | live page: D3 p.1, rotation corrected
- "Extraction uses rules, not a model." | src/dmemo/extract.py:49 | read; POST /api/extract calls no gateway
- "Rent, lease term and termination check later amendments." | src/dmemo/extract.py:81 | live page: lease term NOT FOUND
- "A model answer must quote the page." | src/dmemo/ask.py:73 | ./run.sh test: 48 passed
- "A model memo summary is checked for digits." | src/dmemo/memo.py:49 | read; ./run.sh test: 48 passed
- "17 labelled terms, 13 present and 4 absent." | src/dmemo/corpus.py:154 | counted the answer key
- "The table reports 12 of 17 terms established and 5 routed to an expert." | src/dmemo/api.py:116 | live page

## Not run

- Model answers and model summaries were not tried against the live gateway. The Docker image was not built.

## Pictures

- docs/main.webp: pending
- docs/after.webp: pending

## Unsure

- Nothing.
