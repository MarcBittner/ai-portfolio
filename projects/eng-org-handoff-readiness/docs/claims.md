# Claims

- "The credential milestone moves from 4 to 5 of 12." | src/eoh/engine.py:100 | pressed Mark fixed on the live page: 4 of 12 became 5 of 12
- "Data: 12 systems, 7 of them holding medical records." | src/eoh/library.py:8 | counted the phi entries: S01, S02, S03, S04, S08, S10, S12
- "A verdict is shown and stops no deploy." | src/eoh/engine.py:124 | searched api.py: the gate result is only returned
- "Reasons to reject include digits not found in the prompt, a listed word such as "waive" or "fully", a square bracket, and not opening with the letters of the owning team's name (Platform when there is no owner)." | src/eoh/draft.py:68 | called verify_step with each case
- "Digits match as text, so on S08 a 9 passes because the prompt holds 90." | src/eoh/draft.py:47 | called verify_step with "within 9 days": accepted
- "A sentence saying the agreement is signed passes." | src/eoh/draft.py:87 | called verify_adr with a signed-agreement sentence: accepted
- ""Recommend hiring" slips past on a no-hire candidate." | src/eoh/draft.py:123 | called verify_debrief on Candidate 1: accepted
- "Milestones, gates and votes are plain functions." | src/eoh/engine.py:95 | read engine.py
- "The load check compares row counts and summed totals, so errors that cancel pass." | src/eoh/engine.py:140 | read recon_gate
- "A settlement load is blocked: 33 rows are missing." | src/eoh/library.py:89 | opened Release gates on the live page: 33 rows missing after load
- "Gates: the release gate reads pass or fail marks written into the code for 36 cases; no summarizer runs." | src/eoh/library.py:70 | read _cases: the marks are built from two lists of wrong indexes

## Not run

- None of the Try it steps were skipped. They were done on the live page. The Run it commands were run in a copy of the folder; the server was checked with curl and then stopped.

## Pictures

- Pending. `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

- None.
