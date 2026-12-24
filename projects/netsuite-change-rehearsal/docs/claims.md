# What backs the README

Counts were first worked out from `web/src/sample/orders.csv` with a separate script, then written into the tests.

- "**What it cannot read is held." | web/src/engine/rehearse.ts:91 | the table of unreadable files in web/src/engine/engine.test.ts, and an empty change, a LIKE condition and a looping script in the browser
- "The table shows that 33 orders would stop by mistake if all five went live." | web/src/engine/rehearse.ts:124 | vitest: "advises CR-124 alone, and all five together"
- "The partner's rule holds 8 orders that Finance did not ask to hold." | web/src/engine/rehearse.ts:124 | vitest: "CR-118 stops 8 orders nobody asked to stop"
- "It is fine alone, but its file undoes CR-124, so 10 western orders would sit unseen." | web/src/engine/diff.ts:53 | vitest: "CR-126 is safe alone but undoes CR-124"
