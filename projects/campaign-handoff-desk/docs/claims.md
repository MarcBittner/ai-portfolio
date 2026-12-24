# Claims: campaign-handoff-desk

Runs were local: the app from the Run it block, driven with a headless Chromium, and the tests on Python 3.13.18 and 3.11.18 (6 passed on both).

- "Medical, legal and regulatory (MLR) review is the slowest stage: 10.5 days a task, with 5.1 of them waiting." | src/handoffdesk/analysis.py:73 | app: "10.5 days a task, 5.1 of them waiting"; `test_mlr_review_is_the_slowest_handoff`
- "One person is still 3 hours over, and the page says to escalate." | src/handoffdesk/analysis.py:133 | app: "Escalate: Analytics lead is still 3 h over"
- "Planned hours against capacity for six people, with suggested moves" | src/handoffdesk/data.py:62 | app: six rows, two moves
- "An incomplete piece is not sent." | src/handoffdesk/app.py:93 | app: the button is disabled; a direct POST for a failing piece returned 409; `test_preflight_blocks_send_until_every_item_passes`
- "A move needs the skill and the spare hours." | src/handoffdesk/analysis.py:124 | app: two moves, each to a person with the skill and room; `test_moves_respect_skill_and_capacity`
- "The expected effect is counted from past reviews." | src/handoffdesk/analysis.py:88 | `test_effect_counts_only_send_backs_the_checklist_covers`
- "Of 13 pieces sent back from review, 10 came back for a reason on the checklist." | src/handoffdesk/analysis.py:98 | app: "10 of 13"
- "Without that rework, time in review drops from 5.5 to 3.4 days." | src/handoffdesk/analysis.py:108 | app: "5.5 → 3.4"
- "A bad export is refused with a reason." | src/handoffdesk/analysis.py:29 | app: a bad paste listed the missing columns; `test_bad_exports_are_refused_with_a_reason`
- "Your file changes the first screen only." | src/handoffdesk/app.py:60 | app: the effect numbers were the same after an upload
- "**Data:** 168 tasks from 24 campaigns." | src/handoffdesk/data.py:44 | app: "Tasks read 168, 7 stages"; 24 campaigns times 7 stages
- "Total days, send-backs and hand work for each stage, a bar that splits the days into waiting and working, and a box for your own CSV" | src/handoffdesk/static/index.html:109 | app: columns Days, Wait / work, Sent back, Hours by hand; the MLR review row reads 10.5 and has no number on its bar
- "A check of six items before review that lists the ones that fail, its expected effect, and the written steps with all six" | src/handoffdesk/static/index.html:156 | app: Campaign 25 lists two items, Campaign 28 lists none; the SOP lists six

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app.
- The Dockerfile: no Docker daemon here. The README does not print it.

## Pictures

- `docs/main.webp`, "The stage table, with medical, legal and regulatory review as the slowest": opened the file, that row is marked, with 10.5 days.
- `docs/after.webp`, "What a checklist would have caught in past reviews, and the written procedure": opened the file, it shows "10 of 13" and the start of the SOP.

## Unsure

None.
