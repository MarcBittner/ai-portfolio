# Where the claims are backed

- "The company, its suppliers and all amounts are invented." | src/fluxtie/sample.py:1 | read: the ledger is written out by hand in this file
- "The model never sets the number that counts." | src/fluxtie/checks.py:184 | `pytest -q`, "test_wrong_amount" and the drill "Amount off by one dollar"
- "Netting cannot hide a large movement." | tests/test_checks.py:51 | `pytest -q`, "test_two_moves_that_cancel_are_not_hidden_by_the_net"
- "Only a person knows this" | src/fluxtie/checks.py:215 | `pytest -q`, "test_what_a_person_must_answer"
- "Questions the ledger cannot answer; the answer is marked as a person's" | web/src/text.ts:40 | `npm test`, "the memo names the person's reason as a person's"
- "Cloud hosting changed by only $2,600, but two large moves cancel out, so it still needs an explanation." | tests/test_flow.py:53 | 97,900 - 84,300 - 11,000 = 2,600 by hand
- "Code cannot judge whether the memo itself is true." | src/fluxtie/checks.py:111 | read: the check compares the quote with the memo and nothing else
- "Its total matches the change, and it is still refused: 5 of 8 checks fail." | tests/test_flow.py:36 | `pytest -q`; 27,800 - 18,600 + 19,500 + 240 = 28,940 by hand
