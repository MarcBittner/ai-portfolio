# Claims: site-launch-path

Runs were local: PostgreSQL 16, the app from the Run it block, driven with a headless Chromium. Tests: 10 passed on Python 3.13.18 and 3.11.18, 4 passed in Vitest on Node 22.

- "The launch date is calculated, not typed in." | src/sitepath/schedule.py:4 | app: a delay of the zoning permit to 41 days moved PHX-01 from 3 to 24 days late; no field sets the launch date
- "A rejected permit counts only its planned days, so a blocked site can still look early, as TUL-03 does." | src/sitepath/schedule.py:19 | app after a reset: TUL-03 is "12 days early" while its zoning permit is rejected
- "A repeated or older message does not move the plan." | src/sitepath/api.py:140 | app: same update twice is "duplicate"; API: sequence 5 then 4 is "out of date"; `test_repeat_and_old_updates_change_nothing`
- "Six copies sent at once gave one applied and five duplicates." | src/sitepath/api.py:54 | six threads posted the same update: 1 applied, 5 duplicate, 24 days late, history unbroken
- "The app trusts the sender's numbers: a wrong message with a newer number is applied." | src/sitepath/api.py:147 | posted a delay for the airspace permit dated 2020-01-01 with the next number: applied
- "An early approval waits for a person." | src/sitepath/api.py:144 | app: approved the CLT-04 zoning permit before its design: "Held for a person"
- "Editing a history entry is detected." | src/sitepath/db.py:33 | changed one actor in the audit table with SQL: chain reported broken; `test_history_chain_detects_an_edit`
- "It does not notice a deleted last entry, or someone who rewrites the whole chain." | src/sitepath/db.py:38 | deleted the newest row, and in a second run recomputed the hashes of the whole table: both reported unbroken
- "The server asks for at least 10 characters and does not judge them." | src/sitepath/api.py:20 | API: ten spaces accepted, a missing reason refused
- "Opening a drone delivery site takes a lease, a design, several permits, construction, equipment and test flights, owned by several teams." | src/sitepath/plan.py:6 | API: 12 tasks, six teams; Real Estate has the lease and the zoning permit
- "Press **Override**, type a reason into **Reason (10+ characters)** and press **Mark done**." | web/src/SiteDetail.tsx:100 | app: that is the grey text in the field; the reason was then in **History**
- "The stage of the site's first open task" | src/sitepath/api.py:46 | app: a column of the site table; API: closing the last task of CLT-04 by override left its stage at Site acquisition
- "12 tasks in six stages, with those that set the date marked" | web/src/SiteDetail.tsx:82 | app: no board before a site is picked; for PHX-01 12 tasks, six headings, six marked "sets the date"
- "The last 20 entries for the site: who, what happened and a hash" | src/sitepath/api.py:62 | API: more than 25 changes on PHX-01, 20 entries returned, newest first; app: columns Who, What happened, Entry hash
- "The sender has to send it again under a new ID, or a person closes the task with **Override**." | src/sitepath/api.py:138 | held inspection approval, then closed the pad: the task stayed open, the same ID was a duplicate, a new ID was applied; on AUS-02 an override closed the task after a held approval
- "**Outside tasks:** permits, equipment and the electrical inspection have no **Complete** button." | web/src/SiteDetail.tsx:94 | app: no button on those five tasks of PHX-01, one on each of its four other open tasks; API: 409 for the five

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app.
- The Dockerfile: no Docker daemon here. The README does not print it.
- PostgreSQL 15, which the Dockerfile installs: version 16 was used.

## Pictures

- `docs/main.webp`, "Four sites with forecast launch dates, and the plan of one that is late": opened the file, it shows four rows and PHX-01, 3 days late.
- `docs/after.webp`, "The history after an override, with its reason and entry hashes": opened the file, it shows the override of the electrical inspection with both.

## Unsure

None.
