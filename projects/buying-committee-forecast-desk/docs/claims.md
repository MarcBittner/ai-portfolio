# Claims in the README of buying-committee-forecast-desk

For the reviewer: numbers that are computed or read from the running page, and what was not checked.

## Numbers

- 730K, 265K | tests/test_app.py, rep_commit 730_000 and evidence_commit 265_000

## Sentences

- "The app has two screens, Open deals and New logos. The other four parts appear when you open an account." | src/committee_desk/static/app.js:99 | read: the two tabs are in static/index.html, the four headings are drawn by detail()
- "A missing test set counts only when the system affects people." | src/committee_desk/engine.py:125 | called governance_questions with no test set: no question when it does not affect people, Bias when it does

## Not run

- Every Try it step was run on the live address. Every command in Run it was run, with Python 3.12.
- The container image was not built, and the README does not mention it.

## Pictures

Taken by us from the live address with a headless browser at 1360 px width, with no change to the page. `main.webp` shows the first account open. `after.webp` shows the drafts and questions for the third account. Both are cropped at the top or bottom only.

## Unsure

Nothing. Sentences that could not be proved were left out.
