# Where the README's claims are checked

- "**A percentage cannot hide a wrong rule.**" | src/staleguide/report.py:364, tests/test_rules.py:240 | 39 right button names and one wrong time limit score 97.5 percent. Approval is still refused. A recorded hand check lifts the block, and the README says so.
- "One outdated button name in 40 sentences passes a 95 percent standard." | tests/test_rules.py:240 | 39 of 40 is 97.5 percent, worked out by hand. The guide has no blocker for accuracy.
- "One wrong limit, approver, time limit, permission or required field blocks approval at any score, until it is corrected or a person records why the tool is wrong." | src/staleguide/claims.py:16, src/staleguide/report.py:334 | Approve was sent for guides with each kind of wrong sentence and answered 409.
- "Press **Developer says the flow is right**, then **Use this wording**, then **Approve guide**." | web/src/Panel.tsx:108 | Walked in a browser at 1360 and 390 px. The guide is approved for release 1.8.
- "The supervisor's time limit changed again, so the approved guide is open again, now due Jan. 28." | tests/test_rules.py:217 | Approved Thursday, Jan. 21, 2027. Five business days are Jan. 22, 25, 26, 27 and 28. The screen shows the same date.
- "A version may hold 1 MB of source text, and a check stops after 20 seconds." | src/staleguide/facts.py:22, tests/test_rules.py:427 | Five versions of 0.9 MB each and four long guides: 11 seconds in the 256 MB container, 159 MB at the peak with three such checks waiting in line.
