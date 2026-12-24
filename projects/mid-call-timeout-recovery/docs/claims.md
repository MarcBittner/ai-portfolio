# Claims and where they are backed

- "The banner says the caller heard about one refund and the order system paid two." | tests/test_engine.py:14 | pytest, and the page opened in Chromium at 1360 and 390 px
- "The same call now ends with one refund, and the agent tells the caller it is checking." | tests/test_engine.py:27 | pytest, and the button pressed in Chromium
- "The three rules against the same 13 calls" | src/callrecovery/engine.py:216 | one clean call plus four failures on three writes, counted by hand; test_release_check_blocks_every_rule_except_keyed
- "Only the third rule reads Can ship." | tests/test_engine.py:105 | pytest checks the counts of each rule against numbers worked out by hand
- "This key also allows only one refund per order, so partial refunds would need a finer one." | src/callrecovery/engine.py:146 | read: the key holds the order and the action and no amount
- "A timeout takes 2 s and an answer 0.4 s." | src/callrecovery/engine.py:6 | test_waiting_in_silence_is_measured
- "After 3 s without an answer the fixed text is used." | src/callrecovery/speech.py:11 | test_a_model_that_trickles_its_answer_is_cut_off with a shorter limit, and a container pointed at an address that accepts and stays silent
- "Calls are held in memory, up to 200." | src/callrecovery/api.py:14 | read: the oldest call is dropped above the limit
- "Reset removes only your own call." | tests/test_api.py:34 | pytest, and two browser sessions with one reset
