# Claims in the README

- "The pilot was 92% right, but handwritten scans were 5% of the pilot and are 22% of the client's cases." | tests/test_desk.py:39 | `pytest`: 275 of 300; 16 of 300 cases; 2,600 of 12,000 a month in src/pilotdesk/sample/kinds.csv
- "At the client's mix the rate is 83%." | tests/test_desk.py:41 | `pytest`, worked out by hand in the test
- "You can sign 93% right with 63% handled without a person." | tests/test_desk.py:47 | `pytest`, and pressed in a browser
- "The scans come in, and the plan fails on the half of the pilot that checks it: it backs 84%." | tests/test_desk.py:55 | `pytest`, and pressed in a browser
- "No design reaches 92% now, and the page says how many test cases are missing." | tests/test_desk.py:66 | `pytest`, and pressed in a browser
- "The draft, one design for all, and a design for each kind" | src/pilotdesk/desk.py:43 | `pytest`, and read on the page
- "It is the rate that holds in 9 of 10 worlds the checked counts still allow." | tests/test_promise.py:43 | `pytest`: 0.1 ** (1 / 21) for 20 of 20
- "Both rates hold together in fewer worlds, about 8 of 10 in the sample." | tests/test_promise.py:130 | `pytest`: 0.81 of 200,000 draws
