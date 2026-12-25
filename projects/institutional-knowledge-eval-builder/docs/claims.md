# Claims

- "A question with an answer is scored only if the quote is word for word in a cited section and contains the answer." | src/ikeval/build.py:56 | pytest -q; ./run.sh eval mutation checks
- "Old revisions and known disagreements are held out." | src/ikeval/build.py:102 | live: lab customer showed DRAFT and 8 of 11 items scored
- "In the built set, superseded documents produce no questions, and items on a detected conflict are left out with the reason shown." | src/ikeval/build.py:104 | live: lab table showed the conflict reason; a model proposal citing revision C was rejected
- "conflicts are found only between two documents, with overlapping rule wording, and a model-proposed item is not checked for them." | src/ikeval/build.py:42 | read conflicts()
- "so they give the same result on each run." | src/ikeval/evaluate.py:29 | ./run.sh eval
- "Three customers" | src/ikeval/data.py:130 | read data.py
- "The app is one page with these parts." | src/ikeval/static/index.html:1 | live page
- "pasted text must be between 20 and 6000 characters." | src/ikeval/api.py:49 | read CustomReq
- "Picks a customer and shows each document, revision and status" | src/ikeval/static/index.html:1 | live page

## Run

./run.sh test (25 passed), eval (gate_pass true) and serve (GET /health answered) ran in a copy. Try it steps 1 to 4, the two model buttons and the paste box ran on the live address.

## Not run

- ./run.sh setup as printed: this machine has no ensurepip, so the venv was made with another tool and then filled with the same pip install line.

## Pictures

Pending, added by script: docs/main.webp, docs/after.webp.

## Unsure

None.

- "A model is used only by 5. Let a model answer (live), Answer the items v2 got wrong and Propose a new eval item for this section." | src/ikeval/static/index.html:50 | read the page script
