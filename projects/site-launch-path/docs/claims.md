# Claims: site-launch-path

Runs were local: PostgreSQL 16, the app from the Run it block, driven with a headless Chromium. Tests: 10 passed on Python 3.13.18 and 3.11.18, 4 passed in Vitest on Node 22.

- "The launch date is calculated, not typed in." | src/sitepath/schedule.py:4 | app: a delay of the zoning permit to 41 days moved PHX-01 from 3 to 24 days late; no field sets the launch date
- "A rejected permit counts only its planned days, so a blocked site can still look early, as TUL-03 does." | src/sitepath/schedule.py:19 | app after a reset: TUL-03 is "12 days early" while its zoning permit is rejected
- "A repeated or older message does not move the plan." | src/sitepath/api.py:140 | app: same update twice is "duplicate"; API: sequence 5 then 4 is "out of date"; `test_repeat_and_old_updates_change_nothing`
- "Six copies sent at once gave one applied and five duplicates." | src/sitepath/api.py:54 | six threads posted the same update: 1 applied, 5 duplicate, 24 days late, history unbroken
- "The app trusts the sender's numbers: a wrong message with a newer number is applied." | src/sitepath/api.py:147 | posted a delay for the airspace permit dated 2020-01-01 with the next number: applied
- "An early approval waits for a person." | src/sitepath/api.py:144 | app: approved the CLT-04 zoning permit before its design: "Held for a person"
- "The sender has to send it again under a new ID, or a person closes the task with **Override**." | src/sitepath/api.py:138 | held inspection approval, then closed the pad: the same ID is a duplicate, a new ID is applied
- "Editing a history entry is detected." | src/sitepath/db.py:33 | changed one actor in the audit table with SQL: chain reported broken; `test_history_chain_detects_an_edit`
- "It does not notice a deleted last entry, or someone who rewrites the whole chain." | src/sitepath/db.py:38 | deleted the newest row, and in a second run recomputed the hashes of the whole table: both reported unbroken
- "The server asks for at least 10 characters and does not judge them." | src/sitepath/api.py:20 | API: ten spaces accepted, a missing reason refused

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app.
- The Dockerfile: no Docker daemon here. The README does not print it.
- PostgreSQL 15, which the Dockerfile installs: version 16 was used.

## Pictures

Pending: `docs/main.webp` (site table and PHX-01) and `docs/after.webp` (history after the override).

## Unsure

None.
