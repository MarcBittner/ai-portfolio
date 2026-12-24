# What backs the README

Each line: the sentence, where the code is, what was run.

- "The plan tries the 1,296 mixes of eight settings that keep the filter rule." | src/golive/plan.py:56 | counted by hand: 3*3*2*2*2*2*3*3 = 1,296 without the unfiltered option; the plan reports 1,296 in the browser and in tests/test_api.py
- "Within 3 days, 190 of 500 people can start." | tests/test_api.py:47 | added up by hand: 140 + 35 + 15 = 190; browser walk shows the same
- "The second plan now takes 6.5 days, because the filter inside the search is 3 days of work." | tests/test_api.py:58 | added up by hand: 1 + 1.5 + 3 + 0.5 + 0.5 = 6.5; browser walk shows the same
- "13 of 20 agreed questions fail, and in 8 the prompt holds text the asker may not read." | tests/test_api.py:37 | compared the readers of each shown passage with the asking team by a separate script: 8
- "The gate does not ask a model for its opinion." | src/golive/trace.py:30 | ran the check with no model, a dead address and a silent one: same verdicts, no call made by a run or a plan
- "They do not steer the plan." | src/golive/desk.py:60 | pytest: made the held-back questions impossible, the chosen settings stayed the same
- "Restricted text is not sent to a model." | src/golive/main.py:140 | pressed Answer this question on q5 in the pilot: refused with the document named; a document with the wrong readers ticked would pass, so the limit is stated
- "They must be in the passages it names." | src/golive/answer.py:75 | pytest: 90, ninety, forty-six and 385 from another passage are refused; "ninety" got through before this review
- "A document with no reader ticked is open to nobody." | src/golive/models.py:53 | pytest: a document without readers counts as a leak
- "40 documents of 8,000 characters, 80,000 characters in all, 1,100 pieces and 40 questions." | src/golive/index.py:17 | sent the largest workspace, two plans and four runs at once, to a container with 192 MB: all answered, 107 MB at most
