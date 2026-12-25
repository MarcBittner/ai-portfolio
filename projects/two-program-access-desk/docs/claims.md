# Claims

- "One action serves both audits." | src/access_desk/core.py:192 | live demo, Tidewater download shows TW numbers
- "Results come from the records, not from ticks." | src/access_desk/core.py:120 | live demo, offboarding changed the counts from 6 to 5 failing controls
- "Account and Mac checks are worked out from the current data, and a finding does not close while its check fails." | src/access_desk/core.py:176 | live demo, Verify fix refused with 3 accounts on
- "Risky keeps need a reason." | src/access_desk/core.py:70 | tests/test_desk.py flagged account test
- "A flagged account cannot be kept without one, and an account of a person marked as leaving cannot be kept at all." | src/access_desk/core.py:72 | tests/test_desk.py
- "Manual work stays manual." | src/access_desk/core.py:76 | live demo, vendor portal needs a person
- "seven checks, each with a number in both companies' programs." | src/access_desk/seed.py:58 | counted CONTROLS
- "Eight people, 18 accounts and eight Macs are written in `seed.py`." | src/access_desk/seed.py:6 | counted rows
- "The top shows 6 accounts still on for people who left, 18 accounts not yet reviewed and 6 of 7 controls with exceptions." | src/access_desk/core.py:184 | live demo after Reset sample data
- "It refuses because 3 accounts are still on." | src/access_desk/core.py:180 | live demo

## Not run

Nothing: the Try it steps were walked on the live demo, the commands in a new virtual environment.

## Pictures

Pending.

## Unsure

Nothing kept.
