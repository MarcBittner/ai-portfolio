# What backs the README

Each line: the sentence, where the code is, what was run.

- "Cartons are released only when a lane has room." | src/wavectl/floor.py:97 | pytest (8 passed); jammed a lane in mid-shift: cartons on the belt went round, so the limit is stated
- "A repeated scan message is ignored." | src/wavectl/routing.py:30 | sent the same message twice: no second command; with a new sequence number it diverts again, so the limit is stated
- "Finish times are predicted from simulated shifts, and the error is on the screen." | src/wavectl/model.py:62 | ran `trained()`: 40 and 12 shifts, 542 predictions, errors 2.9 and 10.3
- "On 12 it had not seen, it was off by 2.9 minutes on average." | src/wavectl/model.py:69 | ran `trained()`
- "Dividing cartons by line speed was off by 10.3." | src/wavectl/model.py:70 | ran `trained()`
- "The checkout tests the routing code the floor uses." | src/wavectl/commissioning.py:13 | read both callers (floor.py:55); browser walk: 5 of 7, then 7 of 7

## Not run

- The live address: the network of the machine that wrote this refuses it. The steps were walked on a local server.

## Pictures

- docs/main.webp and docs/after.webp are pending. They come from a script later.

## Unsure

- Nothing open.
