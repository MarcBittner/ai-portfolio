# Claims

- "A model choice waits for your click." | src/orderintake/intake.py:108 | live: PEX line said needs a person with a suggestion, and matched after the click
- "Rules settle the clear lines." | src/orderintake/intake.py:66 | intake.read_order matched a 1 in ball valve to the 3/4 in item
- "An unsettled line holds the order." | src/orderintake/intake.py:121 | "ten ball valve 3/4" was skipped and the order stayed ready; no PO gave can_post false
- "A unique key stops double orders." | src/orderintake/queue.py:54 | live: 0 duplicates with the key, 24 without
- "With the default settings, 520 orders reach the simulated ERP with no duplicates and none lost." | src/orderintake/queue.py:49 | live surge run and queue.run()
- "**Waits:** at the default settings the existing customers' 95th percentile wait is 1 simulated second with fair share on, and 110 or more with it off." | src/orderintake/queue.py:28 | live surge with fair share on and off

## Not run

- The commands were run in a copy of the folder on Python 3.13, not 3.11. All Try it steps were walked on the live address.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
