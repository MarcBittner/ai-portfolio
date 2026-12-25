# Claims checked for the README

- "With read-back on, "done" means the PMS shows the change." | src/pmsdesk/tools.py:37 | ran every vendor and fault with safe on: each "done" run held the fee; with safe off the status read "done (not verified)" on the live demo.
- "If the fee is the one charge on the booking, it is not sent again." | src/pmsdesk/agent.py:48 | InnLedger with lost_reply: one $30 charge, on the live demo and locally. The check compares the whole charge list with the one fee.
- "If that read fails, the write can go out again, and the legacy system, which ignores retry keys, can charge twice." | src/pmsdesk/tools.py:35 | a test adapter whose read fails once after the lost reply ended with charges [30.0, 30.0] and status escalated.
- "An unknown intent, or a quote not found there, ignoring case, is dropped." | src/pmsdesk/reader.py:55 | the test with an unwritten quote was rejected; check() with the quote "a" was accepted.
- "A message with words such as "refund" or "waive" goes to a person." | src/pmsdesk/reader.py:17 | "I want a refund" ended escalated; "Do you offer discounts?" with a late checkout ended done.
- "By default the agent approves checkout up to 14:00 and fees up to $40." | src/pmsdesk/agent.py:9 | set the fee limit to 10 on the live demo: the $35 fee went to a person.
- "Five buttons that set a message, system and fault." | src/pmsdesk/static/index.html:70 | counted the buttons on the live demo.
- "Eval: 17 labelled messages, and runs on both systems when healthy and with each of three faults." | src/pmsdesk/evals.py:31 | evaluate() returned class totals 5, 5, 4 and 3, and four fault rows of four runs.

## Not run

Nothing in Try it was skipped. All steps were pressed on the live demo, where a small model read the messages.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp later.

## Unsure

Nothing.
