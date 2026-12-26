# Claims in the README

- "The version in use ends 24 of 38 runs wrong." | tests/test_agent.py:35 | `pytest`; the 24 squares were listed by hand before the agent was written
- "The open run shows why: the client corrects the accident date, the agent does not look, and the letter asks for $1,100 instead of $6,890." | tests/test_agent.py:52 | by hand: 420 + 420 + 260, and 1,850 + 420 + 420 + 3,940 + 260
- "9 runs still end wrong." | tests/test_server.py:54 | `pytest`, and pressed in Chromium
- "In three of them the letter changes after the approval, and nobody approved the new one." | tests/test_agent.py:40 | accident date, new provider and bill, each just before sending
- "Choose The exact letter, and 6 are left." | tests/test_server.py:55 | `pytest`, and pressed in Chromium
- "The verdict names 8 runs that this breaks." | tests/test_agent.py:118 | `pytest`, and pressed in Chromium
- "A version that survives single faults also runs with a system fault and a changed case together, 360 runs for the sample." | tests/test_agent.py:131 | by hand: 18 faults x 20 changes
- "Four settings that decide how careful the agent is" | src/injurybench/case.py:70 | counted
