# Claims

Local runs: `uvicorn reviewcycle.api:app --port 8900` on a copy of the project, Python 3.13, mongomock 4.3.0. Browser runs: Chromium through Playwright on the live address, whose `app.js` matched the repository's.

## Bold claims

- "The server decides refusals." | src/reviewcycle/service.py:112 | curl: wrong owner 403, wrong manager 403, early manager review 409, writes while closed 409; in the browser the 409 text appeared as a notice
- "Rules on ownership, review order and the closed cycle live in `service.py`, and when a save is refused the page shows the text sent back." | src/reviewcycle/static/app.js:10 | same runs; weights and short-review texts seen on the live page
- "Limit: number ranges are checked in `api.py`, and for those the page says only \"That request was not valid\"." | src/reviewcycle/api.py:45 | curl weight 0, progress 101 and rating 9 gave 422 with a list as detail; in a local browser, weight 0 showed that text
- "Goal weights are capped at 100." | src/reviewcycle/service.py:83 | live page: 50 refused at 70 used, 10 accepted; 20 rounds of 20 parallel POSTs of weight 50 did not pass 100
- "Limit: nothing locks the data between that sum and the save." | src/reviewcycle/service.py:82 | read: sum, then a separate insert, no lock or transaction
- "A manager review waits for the self-review." | src/reviewcycle/service.py:128 | live page and curl: refused before, accepted after
- "Limit: the form is open before then." | src/reviewcycle/static/app.js:122 | live page: form and button shown for Cy before his self-review
- "The text minimum is 10 characters, not a real sentence." | src/reviewcycle/service.py:115 | curl: `Good half` 422; `a         b` 201
- "A closed cycle refuses goal and review writes." | src/reviewcycle/service.py:51 | curl while closed: add goal, progress and self-review all 409
- "Limit: **Restore sample data** still works while closed, and reopens the cycle." | src/reviewcycle/api.py:116 | curl: close, POST /api/reset, status open

## Numbers and other statements

- "You read \"weights would total 120; the limit is 100 (30 left)\"." | src/reviewcycle/service.py:84 | live page after Restore sample data
- "A rating from 1 to 5 and a text" | src/reviewcycle/api.py:53 | curl rating 9 refused
- "Up to 8 entries" | src/reviewcycle/static/app.js:72 | read
- "**Privacy:** the goal and review reads refuse an employee looking at a colleague." | src/reviewcycle/service.py:58 | curl: ben reading ana 403
- "The activity log does not: any known user gets up to 30 entries, with goal titles and review ratings." | src/reviewcycle/api.py:113 | curl as ben and cy returned other people's entries
- "**Known fault:** with `mongomock`, when Cy, Eli or Fay submits a self-review, the team summary fails until that person's manager review is in or the sample data is restored." | src/reviewcycle/service.py:161 | curl for each of the three: summary 500, then 200 after the manager review; Cy also on the live address and in the browser (empty table); Ana and Ben did not trigger it; POST /api/reset also ended it on the live address
- "**Data:** `seed.py` holds six employees, two managers and one HR user, with goals and a few reviews for the employees." | src/reviewcycle/seed.py:1 | counted the lists
- "With `mongomock`, a restart brings them back." | src/reviewcycle/api.py:17 | restarted the local server, seed figures returned
- "With MongoDB, data is kept and the seed loads at startup only if there are no people." | src/reviewcycle/api.py:18 | read only

## Not run

- `docker compose up --build`: no Docker daemon here.
- A real MongoDB server: none available, and the download from fastdl.mongodb.org was refused (403).
- The five Try it steps were walked on the live address, not on the local page.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

- How the team summary behaves on a real MongoDB server. The pipeline compares a missing `manager` field with null, so it may count a review that does not exist instead of failing. The README says it was not run.
