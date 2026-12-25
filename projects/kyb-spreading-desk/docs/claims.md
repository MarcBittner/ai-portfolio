# Claims behind the README

"Local" means the "Run it" commands on a copy of the project (Python 3.13, Node 22), with a local stand-in model gateway giving fixed replies. "Live" means the live address, driven with Chromium. Try it was done on both.

- "One printed total is off by 3,600." | src/kyb_desk/extract.py:153 | Live and local: "printed 856,824, parts add to 860,424, off by 3,600"
- "Code works out the recommendation; the model drafts and suggests." | src/kyb_desk/workspace.py:265 | `run_case` calls no model; outcomes follow from step statuses
- "A case re-run while screening times out is not recommended as cleared." | src/kyb_desk/workspace.py:265 | Live and local: screening set to time out, Re-run all cases now: hold 6, cleared 0
- "The table reader has a built-in test with damaged statements." | src/kyb_desk/evalset.py:89 | Live and local: Run the eval
- "It detected 30 of 30 planted faults and suggested the right value for 17 of 18 keying errors." | src/kyb_desk/evalset.py:89 | Run the eval: "Faults detected 30/30", "Keying errors fixed 17/18"
- "Limit: the set is small and written by the author, and two errors that cancel out inside a total go unseen." | src/kyb_desk/extract.py:153 | Cash raised by 1,000 in a clean file: one finding. Receivables lowered by 1,000 as well: none
- "Server errors from the built-in receiver get up to four tries per delivery, and a healthy receiver refuses a body changed after signing." | src/kyb_desk/workspace.py:315 | Local: fails twice then works: delivered on try 3; down: 4 tries, dead letter; tampered: rejected on try 1

## Not run

- No Try it step was skipped. On the live address one real model memo and one suggestion request were made; the memo was accepted although it was cut off and called a total "overvalued" that is below its parts.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
