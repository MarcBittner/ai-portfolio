# Claims in the README

- "Read the top: **Agent with tools** leads with 97.7%." | tests/test_api.py:26 | `pytest`, the sample with no check on
- "33 agent runs timed out and were never scored." | tests/test_api.py:29 | `pytest`; 33 lines with `dropped` in src/gaincheck/sample/runs.csv
- "The agent drops to 90.6% and loses the lead." | src/gaincheck/sample/runs.csv:308 | 416 of 459 runs right, pressed in a browser
- "It shows 18 test messages next to the tuning example they copy." | tests/test_api.py:31 | `pytest`
- "The advice reads **Pilot: Single model call, with a person checking**, and says 48 more clean cases would settle the open limit." | tests/test_api.py:34 | `pytest`; 183 cases rule out 2%, 135 are there
- "The agent rises to 97.5%, yet the advice stays: at €6 a mistake, the gain does not pay for the agent." | tests/test_api.py:40 | `pytest`, pressed in a browser; 395 of 405 runs right
- "**Zero critical mistakes is not read as none.** With 0 in 135 cases, the true share could still be 2.7%." | src/gaincheck/judge.py:64 | 1 - 0.025^(1/135) = 2.7%, by hand
