# Where each claim is backed

- "**The model never writes an amount.**" | src/guardforce/letter.py:49 | `pytest tests/test_letter.py`: drafts with "$1,600", "two thousand dollars" and "eleven errors" are refused and the template is used
- "Every billed hour is checked against post orders, clock records and officer credentials." | src/guardforce/engine.py:145 | `pytest tests/test_rules.py`: lapsed card, late arrival, reader outage and missing clock-out
- "Billed always equals payable plus disputed plus held, to the cent." | src/guardforce/engine.py:176 | `pytest tests/test_rules.py -k random_weeks` on 300 random weeks, and a longer run of 28,007 random cases
- "Press the first striped orange block on **Parking patrol**. All three nights are paid, and the fill rate rises to 98.16%, over its 98% target." | src/guardforce/engine.py:226 | by hand: (31,320 - 577) / 31,320 = 98.16%, and a browser run of the guided path
