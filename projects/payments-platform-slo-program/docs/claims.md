# Claims

- "The stack can deliver 99.351%, so the wanted target is out of reach, and 14 pages a week is too noisy." | src/slorollout/domain.py:61 | live page: Stack ceiling 99.351%, 14 pages
- "**One set of checks for each plan.**" | src/slorollout/kit.py:52 | api.py propose and check both call judge; six rules in the live table
- "The limit: a plan in wave 3 is scored as if the noise were already fixed." | src/slorollout/domain.py:104 | live: rule planner after column showed Pages / week 7 from 14
- "**A blocked plan cannot be approved.**" | src/slorollout/api.py:91 | live: risky change then Approve was refused with the reasons; unknown id is 404
- "**A target may not be quietly lowered.**" | src/slorollout/domain.py:145 | evaluation case 'loosened for no reason' blocked
- "The limit: the listed targets start at 99.0, so a stack well below that gets no passing plan." | src/slorollout/domain.py:73 | dependency 90 gave ceiling 89.505 and verdict blocked for the rule plan
- "**The arithmetic is code.**" | src/slorollout/domain.py:61 | live ceiling 99.351 = 99.95 x 99.5 x 99.9
- "The label shows whether the model or the rule planner answered, and the table marks each rule pass or FAIL." | src/slorollout/kit.py:78 | live model answer was BLOCKED with failed rows
- "**The check table:** its last column shows the failure wording on some rows that passed." | src/slorollout/domain.py:137 | live table showed '99.0% is lower than the 99.0% the stack supports' on a pass row
- "The audit list is shared by all visitors." | src/slorollout/api.py:14 | one module-level list, read api.py
- "The page threshold is worked out as the burn rate that spends 2% of the budget in one hour, rounded to one decimal, and a plan within about 10% of that passes." | src/slorollout/domain.py:66 | live: 14.4x, 13.4x shown; second reader passed 15 against 14.4

## Not run
- `git clone` in Run it: the repository was already checked out; the other commands were run in a copy of the folder.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure
None.
