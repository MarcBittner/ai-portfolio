# Claims and how they were checked

- "28 of 48 changes needed a person." | web/src/core/lanes.test.ts:136 | `npm test`: the sample is replayed without a refactor. By hand: #408 needs 380 + 24 + 640 + 720 + 30 = 1,794 lines, over the limit of 1,500.
- "Four small refactors bring that to 11." | web/src/core/lanes.test.ts:136 | `npm test`: best plan within 5 days, 4 refactors and 3.5 days.
- "Starting with the most crossing imports saves 3 reviews, the plan saves 17." | web/src/core/lanes.test.ts:138 | `npm test`, and read on the page.
- "It shows the 17 changes the plan frees." | web/src/core/lanes.test.ts:138 | Button pressed in Chromium: 17 rows.
- "The plan changes, and 15 changes still need a person." | web/src/core/lanes.test.ts:136 | `npm test`, and 2 typed on the page.
- "One more change now needs a person, so 12 in all." | web/src/core/lanes.test.ts:69 | `npm test`, and the row ticked on the page.
- "A change may merge without a person when it has one owner, has tests, touches no protected path, and stays inside your reading and test limits." | web/src/core/graph.ts:122 | `npm test`: one case for each reason, and limits that are met exactly.
- "Some free nothing alone, and some send changes back to a person." | web/src/core/lanes.test.ts:105 | `npm test`: a pair that only works together, and a refactor that costs a review.
- "The search tries the combinations of up to 11 refactors." | web/src/core/plan.ts:61 | Read in the code. 11 up to 200 files, then 8, 7 and 6.
- "Over 200 files it tries fewer and may miss a better plan." | web/src/core/plan.ts:65 | A generated repository of 2,939 code and package files and 200 changes: the page named how many refactors it left out, and answered in 7 seconds on the review machine.
- "They match known patterns only, so a check that was swapped for a weaker one gets through." | src/lanes/diffrisk.py:56 | `pytest`: a check with a new expected value raises no risk. Checks are counted, not compared.
- "Its remark must quote a changed line, or it is dropped." | src/lanes/diffrisk.py:107 | `pytest`: an invented line, an unchanged line and an empty line are dropped.
- "Without a model the fixed rules still run, and the screen says so." | tests/test_diffrisk.py:92 | `pytest`, and the container run without a model address and with a dead one.
- "A folder may hold 3,000 code files." | web/src/OwnRepo.tsx:6 | A generated folder of 3,041 files is refused with a message.
