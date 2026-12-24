# Where the numbers in the README come from

Each line: the sentence, where it is in the code, what was run.

- "It ends in a double sign at 30 of 30 moments." | tests/test_rehearsal.py:67 | `pytest tests/test_rehearsal.py -k cut_off_rows`, and pressed in the browser
- "Both copies agree for 2 blocks first." | src/failovergate/rehearsal.py:214 | pressed the red plan in the browser: blocks 4,120,900 and 4,120,901 agree, 4,120,902 is this validator's turn (4,120,902 is divisible by 6)
- "The answer becomes Not before 03:19:22: last renewal plus 300 seconds, plus 10 for clock difference." | tests/test_gate.py:45 | by hand: 03:14:12 + 300 s = 03:19:12, + 10 s = 03:19:22; `pytest tests/test_gate.py`
- "The wait uses 146 of the 4,787 blocks left before the downtime jail." | tests/test_gate.py:35 | by hand: 03:14:30 to 03:19:22 is 292 s, 2 s a block, 146; jailed at miss 5,001, 214 missed, 4,787 left; `pytest tests/test_gate.py`
- "The answer is Start the standby, from block 4,121,025." | tests/test_api.py:27 | by hand: 4,120,877 + 146 + 2; `pytest tests/test_api.py -k guided_path`
- "Each plan, tried at 30 moments, with the first proposal on time and late" | src/failovergate/rehearsal.py:16 | `pytest tests/test_rehearsal.py`
- "A test walks 150 random paths through four of the incidents: an open gate must lead to no double sign." | tests/test_rehearsal.py:96 | `pytest tests/test_rehearsal.py -k whenever_the_gate_opens`; the fifth incident is left out because it differs only in firmware
- "Chain readings older than 120 seconds do not count." | tests/test_gate.py:238 | `pytest tests/test_gate.py -k old_readings`; a reading 121 s old is refused
