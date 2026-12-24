# Claims in the README and where they are proven

- "The queue as asked starts with the attack agent, and only 1 of 5 **reports on time**." | tests/test_api.py:232 | pytest; pressed Queue as asked in the browser
- "The severity grader goes first and 4 of 5 reports hold." | tests/test_api.py:232 | pytest; pressed Find the best order
- "The price: the Corvane report is late, with 135 of 150 scenarios." | tests/test_api.py:232 | by hand: 46 reviewer hours less 4 for a prototype is 42, so 42 + 42 + 21 + 30 = 135 at one hour each; pytest
- "All 5 reports now hold." | tests/test_api.py:232 | pytest; pressed Agree 135 scenarios
- "The grader missed 4 of 60 severe cases, so it leaves the plan." | tests/test_api.py:232 | pytest; counted the sample file in the browser
- "A new build goes first, and 3 of 5 reports hold." | tests/test_api.py:232 | pytest; pressed Use these counts in the plan
- "It saves reviewer time only when the 95% upper bound on its miss rate for severe cases is at or under the bar." | src/buildorder/trust.py:24 | pytest: the 59, 93 and 124 case plans for 0, 1 and 2 misses at a 5% bar
- "One miss in 80 is not enough for a 5% bar." | src/buildorder/trust.py:44 | by hand: 93 cases are needed with one miss; the page shows an upper bound of 5.8%
- "The missing double reads take up to half of the reviewers' week in the plan." | src/buildorder/engine.py:11 | pytest: test_a_grader_without_enough_evidence_first_spends_reviewer_hours
- "A reason comes from a second simulation with one build removed or put first, or from the grader check." | src/buildorder/advice.py:48 | read _why and _hold; the intake agent's reason no longer claims an empty queue
- "Code compares reports, statuses and numbers with the plan." | src/buildorder/note.py:66 | pytest with wrong status, wrong number, swapped count, number in words and missing report; fake gateway with a false count, junk and a 500
- "Limit: code does not judge the wording, so it adds the true status to each line." | src/buildorder/note.py:118 | read render: the tag comes from the plan, not from the draft
- "**Search limit:** it stops after 6,000 outcomes and says so." | src/buildorder/engine.py:10 | sent 8 reports, 8 builds and 20 weeks: stopped at 6,000 and marked incomplete, 5.0 s at half a processor
- "The sample needs 3,972." | tests/test_api.py:232 | pytest
- "At most 8 reports, 8 builds and 20 weeks." | src/buildorder/model.py:85 | read the plan checks; a due week of 40 is refused by name
