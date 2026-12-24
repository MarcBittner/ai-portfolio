# Claims

- "The model only drafts a second opinion." | src/chartdesk/api.py:58 | pressed Draft with AI on the live address; the summary card stayed as it was
- "Rules write the summary at the top." | src/chartdesk/api.py:74 | GET /api/chart/p1 with no gateway set returns the summary
- "A held line among the 8 it can keep is shown there, struck through with the reason." | src/chartdesk/draft.py:34 | live draft showed a held sentence with "Held back: number 50 is not on the cited line"
- "A recorded stop can hold a medication back." | src/chartdesk/verify.py:42 | "Taking lisinopril" citing L3 is held; "Taking atorvastatin" citing L7 for patient p3 passes
- "A relative's illness or a denial can be caught." | src/chartdesk/verify.py:36 | "Breast cancer" citing L5 is held; "Sister has coronary disease" citing L14 is held as a denial
- "A doctor's correction joins the score." | src/chartdesk/evaluate.py:5 | live: Wrong on Atorvastatin for Helen O. changed v2 from 0 to 1 wrong facts; Clear corrections set it back
- "**Release gate:** `v2` is marked to ship when it states no more wrong facts than `v1`, finds no fewer required facts and misses no allergy." | src/chartdesk/evaluate.py:22 | tests/test_core.py gate test, pytest passes

## Not run

- Nothing. Try it steps were run on the live address, and the Run it commands in a copy of the folder.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
