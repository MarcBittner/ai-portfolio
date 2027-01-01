# Claims in the README

- "Of 12 answers from the same approved response, 6 were wrong when sent." | tests/test_desk.py:6 | worked out on paper from the log and the in-force dates, then run as a test: 6 wrong, 5 right, 1 right from a text not in force
- "It is refused: two answers in Canada, where the old version is still approved, would become wrong." | tests/test_desk.py:56 | pressed the button in the container: MI-2204 and MI-2211 newly wrong
- "MI-2221 is open, with 6 h 20 min left to report a hospital stay." | tests/test_safety.py:81 | received Friday 15:20, due Monday 15:20, sample time Monday 09:00
- "One product, English text, 4,000 characters for a message." | src/lookback/main.py:19 | 4,001 characters answered 422
