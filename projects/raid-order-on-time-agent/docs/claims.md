# Claims and where they are backed

- "The live prompt gets 7 of 10 answers wrong." | tests/test_prompt.py:25 | pytest, and the page opened in Chromium at 1360 and 390 px
- "In A-1042 the agent says the raid order is done, but 2 of 3 clears count." | tests/test_rules.py:20 | counted by hand from the six rows in sample.py
- "4 wrong answers are left." | tests/test_prompt.py:26 | pytest, and the button pressed in Chromium
- "1 is left." | tests/test_prompt.py:27 | pytest, and the button pressed in Chromium
- "A-1038 opens: its Hunter already had this week's loot clear, so the booked hours on Monday cannot help and the order is late." | tests/test_rules.py:21 | by hand: reset Tue 17:00, session Tue 19:00, 70 minutes, promised Tue 12:00
- "The count goes from 1 to 3 of 4, and the answer gives a finish time." | tests/test_api.py:52 | pytest, and the button pressed in Chromium
