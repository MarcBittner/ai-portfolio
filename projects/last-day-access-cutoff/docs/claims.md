# Where each claim in the README is checked

Each line: the sentence, the code behind it, and what was run.

- "A laptop nobody has seen has no end time until the log says its wipe is finished." | web/src/engine/model.ts:18 | `npm test`: "does not call a laptop wiped until it has been online" and "gives an unseen laptop an end only when its sent wipe reports back"
- "The main account goes first, unless that step fails and has to wait." | web/src/engine/planner.ts:47 | `npm test`: "moves on from a failed account block"; the older wording "always first" broke on this case
- "A test compares this with every possible order on 60 random lists." | web/src/engine/planner.test.ts:132 | `npm test`: six steps per list, 720 orders each, handovers and failures not included
- "A way counts as proven only when its last log line is a removal, or a refusal after it closed." | web/src/engine/proof.ts:63 | `npm test`: a refusal at 5:02 pm for a portal that closes at 5:43 pm is "no-proof"; this failed before the fix
- "Everything will be closed by 5:43 pm." | web/src/engine/planner.test.ts:47 | by hand: 3 + 10 + 4 + 4 + 2 + 5 + 3 + 12 = 43 minutes after 5:00 pm; the care record closes itself at 3 + 40 = 43
- "That step moves to 5:43 pm, the others go first, and the new end is 5:53 pm." | web/src/engine/planner.test.ts:98 | by hand: failed at 5:13 pm, plus 30 minutes of waiting, plus 10 minutes of work; walked in the browser
- "One person cannot make it, so the plan names two steps for a second person." | web/src/engine/planner.test.ts:71 | `npm test`, and walked in the browser at 1360 and 390 px
- "The checklist is done at 5:08 pm, but 6 ways into member records are still open at 6:00 pm, and 5 have no end date." | web/src/engine/planner.test.ts:18 | by hand: 3 + 2 + 3 = 8 minutes; Google Workspace ends after 14 days, five others have no end; walked in the browser
- "The content security policy blocks fetch calls and form posts, and the server has no address that takes data." | src/lastday/main.py:11 | `pytest -q`: the policy header, and a POST answers 405
