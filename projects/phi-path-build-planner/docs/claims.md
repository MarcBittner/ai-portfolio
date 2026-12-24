# Where the numbers and strong words in the README come from

- "At 15 weeks the advice changes to a different build." | src/phipath/plan.py:148 | pressed + at 14 weeks, the advice changed to sign-in handover and sign-off queue, 320 hours
- "The build changes, two other projects drop out, and the page says what your mark costs: 30 hours a week." | tests/test_plan.py:60 | pytest, and marked it in the browser: 310 became 280, Benefits question assistant and Triage notes dropped out
- "at 14 weeks, 5 of 7 projects can go live, for 14 weeks of work and 310 staff hours a week" | tests/test_plan.py:22 | pytest, worked by hand in the comment
- "The plan is compared with a full search of every combination" | tests/test_plan.py:106 | pytest, six random sets of hours and weeks
- "Each project must appear once with the right decision." | tests/test_note.py:49 | pytest, notes with a project left out, added or given another decision are refused
- "A common phrase that contradicts a decision is refused, and so is a promise of compliance." | src/phipath/note.py:88 | pytest, four contradicting notes and one promise are refused; a rarer phrase can get through
- "Twelve designs of that size took under 10 seconds on half a processor core." | src/phipath/fixes.py:184 | measured 2026-12-24 in the container with 192 MB and half a core, 7.5 and 7.3 seconds, twelve different designs with 17 findings each
