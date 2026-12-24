# Claims and what was run to check them

Run on this code with Python 3.13 and Chromium, on a local server with the in-process stand-in, and on both Google emulators.

- "150 shoppers send 180 messages, because 30 are sent twice." | src/dropday/shop.py:28 | ran the drop in Chromium: 180 messages from 150 shoppers, 30 repeats ignored
- "The result says no shopper was given stock twice." | src/dropday/static/index.html:98 | same run as the line above
- "Now 10 shoppers were given stock twice, and 11 units are locked up." | src/dropday/shop.py:134 | ran it with the check off, on the stand-in and on the emulators
- "46 orders wait in the dead-letter topic, where failed messages are kept." | src/dropday/shop.py:121 | ran it with size M failing, on the stand-in and on the emulators
- "**A repeat takes no stock.**" | src/dropday/shop.py:45 | pytest test_repeats_take_no_stock on both backends
- "Only the same ID counts: two orders from one shopper with different IDs are two orders." | src/dropday/shop.py:103 | read the key; there is no shopper field in Order
- "**The check and the stock change happen together.**" | src/dropday/gcp.py:130 | tests with both emulators on: 9 passed
- "**A failing order steps aside.**" | src/dropday/shop.py:9 | pytest test_failing_service_dead_letters_then_replays on both backends
- "Starting a new drop first throws the waiting orders away." | src/dropday/memory.py:17 | parked 46 orders on the stand-in, ran a new drop: the 46 were gone. The Google backend drains them in reset (read, not run)
- "**The row count is an estimate.**" | src/dropday/shop.py:141 | pytest test_rows_needed; the app inserts one row per size

## Not run

- The live address: this network refuses it. The Try it steps were done on a local server from the same code.
- The build of the `Dockerfile`: it stopped at the step that installs Java with apt, with exit code 100. The two emulators from the same images were run on this machine instead, and the app and tests ran against them.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing left in the README.
