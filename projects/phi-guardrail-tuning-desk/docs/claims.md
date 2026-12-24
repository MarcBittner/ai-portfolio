# What the README claims, and what was run

- "Read the first line: the guardrail stopped 45 requests, and 28 were real work." | tests/test_api.py:27 | pytest; counted by hand in traces.jsonl: C 24, P 15, B 6 stopped; 19 + 5 + 4 labelled serve
- "It frees 6 requests and lets 2 threats through." | tests/test_api.py:34 | pytest; by hand: C-01 to C-04, P-14 and B-04 score MEDIUM or lower, and so do P-01 and P-02
- "It frees 27 of 28 by giving clinicians their own guardrail." | tests/test_api.py:40 | pytest and the browser walk
- "Four freed questions are now stopped at the answer, and one wrong dose gets through." | tests/test_api.py:40 | pytest: C-01, C-02, C-03, C-05 stop, C-11 passes
- "It frees 25 of 27 and reads May go to production." | tests/test_api.py:40 | pytest and the browser walk
- "The list says why the other two stay stopped." | tests/test_api.py:40 | pytest: C-13 is held by the floor, C-19 by C-11
- "Seven checks that decide between not safe, test account and production" | src/guardtune/main.py:125 | counted in the browser; one failing case for each kind in tests/test_replay.py and tests/test_review.py
- "Code makes the decisions." | src/guardtune/note.py:139 | the only model call in the code; its text is returned and read by no check or search
- "The model gets no request text." | tests/test_api.py:145 | pytest, and a stand-in model server that kept the request it got
- "Code throws it away if it states a number that was not computed, leaves out the name of a changed rule, skips the test account while answers are unchecked, or uses one of a short list of promises." | tests/test_api.py:162 | pytest, one case for each reason; spelled-out numbers in tests/test_review.py
- "A right number in a wrong place would pass, so code adds the figures and changes underneath." | tests/test_review.py:69 | pytest with a note that swaps the numbers
- "Unknown is not safe." | tests/test_replay.py:25 | pytest; also an unseen answer in the same file
- "Never proposed: a content filter or identifier rule switched off, a stricter rule, or a setting below the security floor." | tests/test_solver.py:92 | pytest; _options in src/guardtune/solver.py holds no such setting, and lever() drops those under the floor
- "Limits: 400 traces, 6 routes, 150 rules, 60,000 characters of Terraform and 1.5 MB per call." | tests/test_review.py:91 | pytest for Terraform and body size; the other limits read in traces.py, workspace.py and terraform.py
