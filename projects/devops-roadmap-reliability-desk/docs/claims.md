# Claims

Each line quotes the README, names the code behind it, and says what was run against the app or its code.

- "**Code picks the plan, and the model only words the brief.** Required projects come first, then one per team, then the best value for the time. It fills step by step, so a better mix can exist: in the audit quarter another valid plan scores 75.0 on the desk's own scale, against 69.7." | src/devops_desk/engine.py:72 | Read plan(): no model call. Searched the valid project mixes per situation with the desk's own value and cost: the audit quarter has one worth 75.0, the plan is worth 69.7. The steady quarter's plan is the best one.
- "**A brief with an unknown number is thrown out.** Code compares each figure with the numbers the desk worked out. It does not read the sentence, so a number written as a word, or a right number in the wrong place, gets through." | src/devops_desk/narrative.py:85 | Stand-in gateway replies in the page: "9.31" rejected. "Twenty engineer-quarters" and "Pages fall to 7.80 a week" accepted, which are the limits named.
- "**Some promises are blocked by a word list.** "Zero downtime" and "guarantee" are refused. "No downtime and full compliance" passed in a test." | src/devops_desk/narrative.py:15 | Stand-in reply "zero downtime" rejected. "No downtime and full compliance" accepted.
- "**The brief works without a model.** If no model replies, is busy or fails the check, you get the text written by code. The source line says which one you are reading." | src/devops_desk/narrative.py:106 | Stand-in answered HTTP 500, then 429, then a bad draft: the code-written text came back with a different source line each time.
- "**A broken plan is refused with the reason.** Code checks time, order, required projects and all three teams. The page offers seven prepared plans; your own can be checked only through the API." | src/devops_desk/engine.py:183 | Pressed the button on all seven: each rejected with its own reason. Read the page: it has no field for a plan.
- "After on-call and upkeep, 7.85 are left for the roadmap, and the plan uses 7.8." | src/devops_desk/domain.py:233 | Read the page: 7.85 left, 7.8 used.
- "Each is rejected with a reason." | src/devops_desk/bad.py:5 | Pressed all seven buttons.
- "Five situations, the time left for new work, and 18 projects ranked with an outcome and a reason" | src/devops_desk/domain.py:126 | Counted 5 buttons and 18 rows in the page.
- "Each step is marked "pass" or "manual"." | src/devops_desk/ops.py:223 | Opened the four changes in all five situations. The list below the steps names the projects.
- "**Time:** new hires count half. On-call takes 15% of the team, and double in the rough quarter. A reserve for upkeep comes off too." | src/devops_desk/domain.py:231 | Read the page for three situations: on-call 1.65 of 11, then 3.3 of 11 in the rough quarter, 9 effective with four new hires.
- "**Tests:** they cover the time sums, the plan rules in all five situations, the seven risky plans, recovery, the delivery path and the brief check." | src/devops_desk/bad.py:5 | Read the four test files. 39 passed.
- "**What stays open:** an overdue task and tasks without an owner still count as gaps after the plan, because a budget does not assign a person." | src/devops_desk/ops.py:140 | Scored a plan with all 18 projects: 2 gaps remain, the overdue task and the unowned tasks.

## Not run

- The live address: this session's network refuses it. All five steps were done in Chromium against the app started locally with the printed commands (on another port).
- A real model: no gateway is reachable from here. A local stand-in gateway gave the replies listed above.
- `pytest -q`: 39 passed.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later by a script.

## Unsure

Nothing left in the README.
