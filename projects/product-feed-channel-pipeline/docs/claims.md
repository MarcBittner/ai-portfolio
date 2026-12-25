# Claims

- "A proposal is checked by code before it is used." | src/feedpipe/repair.py:148 | local: AI repair run, each proposal showed accepted
- "Only title, description and category can be proposed." | src/feedpipe/repair.py:25 | local: eval cases price rewrite and unknown field rejected
- "A proposed title keeps the brand and uses the original words." | src/feedpipe/repair.py:95 | local: eval cases dropped brand, added words rejected
- "A held item is not sent to that channel." | src/feedpipe/pipeline.py:117 | local: RGL-0008 and RGL-0009 held, not in the sent feeds
- "Press the row RGL-0005, a title stuffed with sales words." | src/feedpipe/data.py:49 | local: pressed the row
- "Open RGL-0007: the category proposal "505" is accepted." | src/feedpipe/repair.py:133 | local: opened the row
- "Look at RGL-0008, a bad barcode, and RGL-0009, a picture link without https." | src/feedpipe/data.py:55 | local: both held
- "Press 1. Run the pipeline (no AI)." | src/feedpipe/static/index.html:1 | local: pressed
- "Press 3. Run the eval." | src/feedpipe/evaluate.py:17 | local: 13/13

## Not run
The steps were run on a local copy; no public demo is running. The Run it block was run in a fresh copy with the virtual environment made by uv, because this machine has no ensurepip. No model was connected.

## Pictures
Pending.

## Unsure
None.
