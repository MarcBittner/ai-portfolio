# Claims

Paths are inside this project. "Run copy" is a copy installed with `pip install -e ".[dev]"` on Python 3.13.

- "You see the sequence of operations and 15 points, each with a clause number." | src/pointsdesk/data.py:24 | live: Points schedule (15)
- "One points list drives the controller check, the review, the checkout and the export." | src/pointsdesk/data.py:22 | read rules.py: fit, review, progress and points_csv read the points
- "The limit: controller parts and vendor submittals are separate data, and the checkout does not look at either." | src/pointsdesk/app.py:95 | run copy: passed every point with no controller selected
- "A controller fits only with 15% spare on each I/O type and the protocols the points need." | src/pointsdesk/rules.py:20 | live: DC-8 does not fit, DC-12 fits
- "The limit: network points take no capacity, so the number of devices on a bus is not checked." | src/pointsdesk/rules.py:15 | read the code: NET is not counted
- "You can still select a controller that does not fit." | src/pointsdesk/app.py:67 | live: DC-8 selected and shown as not fitting
- "The review is fixed rules, not a language model." | src/pointsdesk/rules.py:48 | read the code; live findings
- "The limit: it checks nothing else about a part, and the findings table has no clause column, though the CSV does." | src/pointsdesk/rules.py:118 | live table has no clause; CSV has one
- "A transmitter range that covers the design but is more than three times as wide gets a note." | src/pointsdesk/rules.py:8 | live: UF-DP note on revision A
- "The limit: a note does not block, and a review with only notes reads "Approved as noted"." | src/pointsdesk/rules.py:92 | run copy: one equipment read Approved as noted
- "A failed point needs a note." | src/pointsdesk/app.py:100 | tests pass: blank note returns 422
- "The limit: a pass needs no note or name, and the page can read ready for acceptance while submittals are still rejected." | src/pointsdesk/rules.py:140 | run copy: ready True with two submittals Revise and resubmit
- "Shared state: selections, revisions and checkout results are held in memory." | src/pointsdesk/app.py:15 | read the code

## Not run

- Docker build: no Docker here.

## Pictures

Pending: a script adds main.webp and after.webp.

## Unsure

Nothing.
