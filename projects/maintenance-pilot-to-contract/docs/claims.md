# Claims checked against the code

- "It says "Propose the production contract", with four criteria marked Met." | src/pilotdesk/case.py:59 | live page walk; tests/test_pilot.py
- "Five healthy motors are flagged and the decision changes to "Extend the pilot"." | src/pilotdesk/pilot.py:119 | live page, threshold 0.20: TM-101, 103, 104, 120, 124
- "set **Price per motor per year ($)** to 900 and press **Recalculate**. The decision changes to "Reprice before proposing"." | src/pilotdesk/case.py:55 | live page walk
- "Code writes the results and the money." | src/pilotdesk/draft.py:40 | POST /api/readout locally with no model
- "It rejects digits, percent and dollar signs, a fixed list of number words, and words such as "criteria" or "proven"." | src/pilotdesk/draft.py:28 | tests/test_pilot.py stub replies
- "Figures spelled in other words, and claims phrased around the list, get through." | src/pilotdesk/draft.py:65 | stub reply "the detector caught each fault" was kept
- "It learns from 20 simulated motors, half with a planted defect, and is scored on 24 others." | src/pilotdesk/pilot.py:14 | code read
- "A flat stretch at the very start or end is missed, as are faults such as sensor drift." | src/pilotdesk/signals.py:49 | data_problem on a signal with the first or last 3000 samples held: no problem reported
- "The page shows a 95% interval beside the count, because seven defects is a small sample." | src/pilotdesk/pilot.py:94 | live page: 65% to 100%
- "Plain alarm:** overall vibration 35% above the motor's own first four usable weeks" | src/pilotdesk/pilot.py:122 | code read
- "A proposal to go to production needs a value of at least twice the fee and a gross margin of at least half." | src/pilotdesk/case.py:55 | code read; live page at price 900
- "A reply in an unexpected shape can fail the request." | src/pilotdesk/draft.py:101 | code read: IndexError and AttributeError are not caught

## Numbers
- "Move **Alert threshold** to 0.20." | src/pilotdesk/case.py:9 | live page walk
- "In **The fleet contract**, set **Price per motor per year ($)** to 900 and press **Recalculate**." | src/pilotdesk/case.py:17 | live page walk
- "Defect pulses repeat at the outer or inner race frequency of a 6205 bearing and ring at about 3.2 kHz." | src/pilotdesk/signals.py:39 | code read: ring at 3200 Hz
- "**Plain alarm:** overall vibration 35% above the motor's own first four usable weeks, also two readings in a row." | src/pilotdesk/pilot.py:26 | code read: TODAY_RISE = 1.35

## Not run
- `pip install -e '.[dev]'` was not run as written; the same packages were installed with uv into a venv, then `pytest -q` (8 passed) and `python -m pilotdesk` were run.
- A model endpoint was not configured locally. The live page answered "Draft the readout" with a model reply that was rejected.

## Pictures
pending

## Unsure
none
