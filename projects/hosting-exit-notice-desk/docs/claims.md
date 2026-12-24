# Claims and what backs them

Each line: the sentence in the README, where the code or test is, what was run.

- "On paper everyone is off by 4 July, before the term ends." | src/exitdesk/decision.py:242 | Walked in Chromium at 1360 and 390 px against the container. By hand: the last client works weeks 15 to 21, cutover Saturday 5 June 2027, then 4 weeks with the old copy, so 4 July.
- "At the pace of the finished moves, clients go dark in 20 of 100 runs." | src/exitdesk/decision.py:91 | Walked in Chromium at 1360 and 390 px against the container, 2,000 runs with a fixed seed
- "The answer becomes Send notice. Leave when the term ends. and the expected cost falls from $17.96M to $17.06M." | tests/test_decision.py:129 | Walked in Chromium at 1360 and 390 px against the container; the test checks the change of answer
- "Select Skylark Air in the timeline, leave Weeks of extra work at 4 and press Rehearsal failed." | web/src/Decision.tsx:144 | Walked in Chromium at 1360 and 390 px against the container
- "Notice is safe again, at $16.95M." | src/exitdesk/decision.py:326 | Walked in Chromium at 1360 and 390 px against the container; `test_sample_story` checks the answer
- "It redraws the record itself first, because nine moves are weak evidence." | src/exitdesk/schedule.py:79 | Counted nine rows in `src/exitdesk/sample.py`; their mean of actual over planned is 1.229 by hand and 1.23 on the screen
- "If clients could still be on the old platform when the supplier may switch it off, in more runs than you accept, that option is ruled out however cheap it is." | src/exitdesk/decision.py:97 | `test_the_tolerance_is_a_limit_not_a_price`; tried limits 0 and 60 on the same plan and got different answers
- "A client that misses its last weekend before a change freeze waits until the freeze ends." | tests/test_schedule.py:45 | Test, with a freeze that starts on the Sunday as the hard case
- "Clients that accept only US staff wait for US staff." | tests/test_schedule.py:58 | Test with a free person in India that must not be used
- "Each commitment year costs the usage or the commitment, whichever is higher." | src/exitdesk/decision.py:81 | `test_aws_bill_is_the_commitment_or_the_usage_whichever_is_higher`, one case on each side, worked out by hand
- "The server gets it with each request, answers and keeps nothing, so visitors never see each other's plan and a restart loses nothing." | tests/test_api.py:39 | Eight requests from two plans at once; a second browser saw the untouched sample; stopped and started the container in the middle of a visit and went on
- "2,000 runs, or 1,000 with more than ten clients." | src/exitdesk/decision.py:23 | Read from the code and from the count on the screen
- "The search is compared with every possible order on a small plan." | tests/test_decision.py:145 | Test: four clients, all 24 orders; the search ends within half a percent of the best
- "Pages still load meanwhile." | tests/test_api.py:77 | Sixty requests held in line while `/health` answered
