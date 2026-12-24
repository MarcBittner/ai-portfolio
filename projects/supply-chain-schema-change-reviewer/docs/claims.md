# Claims

- "A model review is used only if its list of findings and its verdict match what code derives from the facts." | src/gate/domain.py:85 | live bad proposals rejected; live model reply with wrong findings rejected
- "Its summary is only checked for length, so its wording can still be wrong." | src/gate/domain.py:87 | read the check
- "A required column with no default, or a plain index build, is flagged only on a table over 1,000,000 rows." | src/gate/domain.py:48 | read truth(); live cases
- "Six invented database changes" | src/gate/domain.py:34 | live case list
- "Five hand-written wrong reviews you can send to the checker" | src/gate/domain.py:105 | pressed all five live: rejected
- "Runs the six cases and five wrong reviews and shows each result" | src/gate/evaluate.py:13 | live Eval 11/11
- "The unit rule expects 423.776 board feet per cubic metre and flags a factor more than 0.01 away." | src/gate/domain.py:54 | read truth()
- "After 200 runs, two people using it at once can approve each other's run." | src/gate/api.py:63 | read: run ids repeat after 200

## Not run

- none

## Pictures

pending

## Unsure

- none
