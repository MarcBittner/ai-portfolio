# Claims

Each sentence of the README that carries a computed number or an absolute word, where it is in the code, and what was run.

- "The sponsor sees 80.5% for people who took the course and 67.2% for the rest." | src/causedesk/engine.py:165 | Sample table summed by hand: 1772 of 2200 with the course, 1479 of 2200 without. The page shows the same.
- "Like for like it is 74.2% and 73.9%." | src/causedesk/engine.py:179 | By hand: 1411/1600 and 361/600 with the course, 531/600 and 948/1600 without, equal weights: 74.18 and 73.88.
- "All requests" | web/src/App.tsx:80 | The name of the first screen, as on the back button. Pressed on every request page.
- "It becomes *Build smaller*: a 60 hour practice session, not a 280 hour course." | tests/test_api.py:39 | pytest, and the same clicks in a browser at 1360 and 390 px.
- "It waits, because safety work took 320 of the 360 hours." | tests/test_api.py:42 | pytest, then 380 typed in the browser: the note is gone and the row says fits.
- "Quotes do not approve a course." | tests/test_engine.py:210 | pytest: each cause, for and against, on a table that backs no work. No design hours in any of the ten cases.
