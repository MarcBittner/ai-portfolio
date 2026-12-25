# Claims checked for the README

- "The model reads terms and rewords text; code computes the money." | src/carry_engine/terms.py:121 | read extract(): a model value is used when the rules found none; the figures come from waterfall.py
- "A term from the model needs a quote that states its value." | src/carry_engine/terms.py:97 | pytest test_model_answers_need_a_real_quote passed; "There is no preferred return of 8%." was read as 8
- "A memo where the rules read two different values for one term is blocked." | src/carry_engine/terms.py:113 | pressed the draft memo: cannot be approved; a memo saying "record carry at 35%" was read with no problem; Run waterfall still ran on the old approval
- "The audit log is hash-chained, and triggers block changes to a stored entry by UPDATE or DELETE." | src/carry_engine/ledger.py:15 | pytest DELETE raised IntegrityError; verify() on rows with the last one removed returned ok
- "This deal-by-deal plan shows a clawback owed of $1,132,284.02." | src/carry_engine/waterfall.py:111 | ran step 4 on a local server

## Not run

- The Try it steps on a live address: the project is listed as taken down. All five were run against a local server.
- `./run.sh serve`: the server was started with the same uvicorn command without --reload.

## Pictures

pending

## Unsure

nothing
