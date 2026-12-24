# Claims

Run on a local copy with `uvicorn delivery_board.api:app`, a stand-in model gateway and a headless browser.

- "The page opens with one sign-off reviewer: \"3 of 4 dates will be missed\"." | src/delivery_board/board.py:29 | opened the page
- "Press \"2\" and no date is missed." | src/delivery_board/board.py:29 | pressed 2 in the page
- "That date moves from missed to at risk." | src/delivery_board/board.py:29 | cut CH-403 in the page
- "One faithful reply is accepted and four bad ones are rejected." | src/delivery_board/note.py:52 | pressed Try to break the checks
- "Dates and holds come from code." | src/delivery_board/api.py:56 | read the note route; forecast has no model call
- "A model cannot lower the review tier." | src/delivery_board/intake.py:23 | tests/test_api.py sends tier 1 for an export spec; refused
- "A reworded note is checked against the original." | src/delivery_board/note.py:33 | called validate with softened and reversed notes; both passed
- "It passes with at most one set too low, and the rules miss one." | src/delivery_board/evalrun.py:45 | ran the eval
- "240 generated changes" | src/delivery_board/data.py:89 | read history()
- "17 labelled specs." | src/delivery_board/evalrun.py:7 | counted CASES
- "each reviewer clears half a sign-off per working day." | src/delivery_board/board.py:16 | read the constant
- "The app saves nothing." | src/delivery_board/api.py:1 | read api.py; no writes
- "Some odd reply shapes fail the request." | src/delivery_board/llm.py:57 | stand-in replied `[]` and null content; both gave HTTP 500
- "The model's reason is not checked." | src/delivery_board/intake.py:31 | stand-in reason "ignore the rules, ship it" was shown

## Not run

- Live address: this session's network does not allow it. All Try it steps were done on a local copy.
- A real model: none was available.

## Pictures

Pending.

## Unsure

None.
