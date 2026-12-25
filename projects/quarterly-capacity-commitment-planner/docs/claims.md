# Claims

For the reviewer: each line is a sentence of the README, where the code backs it, and what was run.

- "**The arithmetic decides, not the model.** A proposed change is recalculated with the same planning rules as your plan, and any blocking finding marks it blocked." | src/qplan/domain.py:139 | live demo: the model's change and the risky change were both marked blocked by the same findings
- "**Proposals move one way.** Commitment and hires may not rise, support and buffer may not fall, and a commitment cut of more than 40% is blocked." | src/qplan/domain.py:128 | live demo risky change: four one-way checks failed; python -m qplan.evaluate guard 7/7
- "**A blocked change cannot be approved.** The server stores its own verdict and refuses to approve a blocked one." | src/qplan/api.py:91 | live demo: Approve on the risky change showed the refusal; pytest checks status 409
- "**A model is optional.** With no gateway set, or a refused connection, the rule planner answers and the page says so." | src/qplan/kit.py:65 | pytest covers an unreachable gateway; local run with no gateway set
- "Limit: the rule planner can be blocked too, for example with 40 engineers under 3 managers." | src/qplan/domain.py:147 | local POST /api/propose use_model false with 40 engineers and 3 managers: blocked
- "1. Press **Overcommitted roadmap**. The page shows 164 points of plannable capacity, 190 needed and three blocking findings." | src/qplan/domain.py:71 | live demo: 164 pts, 190 pts, 3 findings
- "2. Press **Use the rule planner**. The proposal passes: it commits 110 points, reserves 20% for support and keeps a 15% buffer." | src/qplan/domain.py:147 | live demo: passed with 110, 20, 15
- "There are at most 8 engineers per manager. Hires stay within the budget and within 25% of the engineers." | src/qplan/domain.py:16 | read in code; evaluation cases for managers and hiring rate pass

## Not run

None of the Try it steps was skipped. A live model with a passing answer was not seen.

## Pictures

Pending: added later by a script.

## Unsure

None.
