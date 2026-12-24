# Claims checked against the code
- "It says **Propose the production contract**, with four criteria marked **Met**." | src/pilotdesk/case.py:59 | tests/test_pilot.py::test_default_pilot_passes_and_beats_the_vibration_alarm and a browser walk
- "Move **Alert threshold** to 0.20. More healthy motors are flagged and the decision changes to **Extend the pilot**." | src/pilotdesk/pilot.py:119 | browser walk at threshold 0.2: 5 healthy motors flagged
- "set **Price per motor per year ($)** to 900 and press **Recalculate**. The decision changes to **Reprice before proposing**." | src/pilotdesk/case.py:55 | browser walk
- "It learns from 20 motors with past repair records and is scored on 24 others." | src/pilotdesk/pilot.py:14 | code read
- "The page shows a 95% interval beside the count, because seven defects is a small sample." | src/pilotdesk/pilot.py:94 | browser walk: 65% to 100%
