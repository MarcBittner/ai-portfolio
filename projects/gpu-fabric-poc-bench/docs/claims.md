# Claims

- "The pass marks are inputs to the run." | src/fabricbench/poc.py:48 | set one link down to 100 and ran again: 4 of 5
- "Each run compares two setups." | src/fabricbench/poc.py:67 | ran the three sample customers: both tables filled
- "The model counts shared traffic." | src/fabricbench/sim.py:55 | read collective and incast; pytest -q 10 passed
- "Sign-off needs five passes and headroom that fits." | src/fabricbench/poc.py:83 | 2000 m cable with 8 MB buffer: 5 of 5 but no sign-off
- "The report is written by code." | src/fabricbench/poc.py:104 | downloaded the report from the page
- "The banner recommends proceeding. The first setup fails on all-to-all traffic and the second passes five of five." | src/fabricbench/poc.py:10 | ran step 1: ECMP all-to-all 38%, spraying 5 of 5
- "Three sample customers, with editable size, speed, switch and cable settings" | src/fabricbench/poc.py:9 | clicked the sample buttons
- "Five pass marks you can change before a run" | src/fabricbench/poc.py:23 | read the criteria
- "Flow control headroom must be under half the switch buffer." | src/fabricbench/design.py:72 | read headroom_fits
- "16 senders into one port, with simplified congestion marking and pause frames." | src/fabricbench/poc.py:28 | read senders

## Not run

- The live address: this session's network refuses the host. The Try it steps were done on a local run.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing.
