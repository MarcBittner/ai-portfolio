# Claims in the README and what backs them

Browser means Chromium at 1360 and 390 px against the container with 192 MB of memory.

- "The site scores 78, **Pursue**." | tests/test_api.py:38 | pytest; by hand 100 × 0.92 × 0.85 × 0.80 × 0.70 × 0.92 × 0.55 = 22.2, and 100 - 22.2 rounds to 78
- "Of 9 records, 5 events count." | web/src/view.ts:20 | browser: R1, R3, R5, R6 and R9 are marked Counted
- "The link disappears and the score drops to 50, **Watch**." | tests/test_api.py:38 | pytest; by hand 100 × 0.92 × 0.85 × 0.70 × 0.92 = 50.4, and 100 - 50.4 rounds to 50
- "The score rises to 91." | tests/test_api.py:38 | pytest; by hand 50.4 × 0.80 × 0.40 × 0.55 = 8.9, and 100 - 8.9 rounds to 91
- "Harbor Row: two lots share an agent, but 2,400 companies use it, so it is a filing service" | tests/test_api.py:47 | pytest; the limit is 25 companies, set in src/signalchain/rules.py:41
- "7 Elm Court has five records about one private event and stays at 8." | tests/test_api.py:47 | pytest; browser for the count
- "**One event reported five times counts once.**" | src/signalchain/rules.py:92 | pytest tests/test_rules.py; browser on 7 Elm Court: four of five records are marked Repeat
- "The same kind of event on the same lot within 21 days is treated as a repeat." | src/signalchain/rules.py:42 | read the rule; pytest tests/test_rules.py
- "Alone it cannot lift a site above 15 points." | tests/test_rules.py:32 | pytest with three such events on three lots, which would add up to more than 15
- "A brief must state the right score and cite public records that count." | tests/test_reader.py:15 | pytest with a wrong score, no score, no record and a record that does not count
- "It waits 10 seconds for a note and 20 for a brief." | src/signalchain/reader.py:20 | browser against a gateway that does not answer: 10.4 s and 20.4 s, then the rules answer
- "Visitors do not change each other's view, and back and reload work." | tests/test_api.py:54 | pytest; browser: reload at week 2, then back twice
