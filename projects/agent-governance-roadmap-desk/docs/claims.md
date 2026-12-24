# Claims, for the reviewer

Everything was run on a local copy with Python 3.11, because this session's network blocks the live address. "Browser" means Chromium against that local copy.

- "The order comes from a formula with four sliders." | src/agrd/core.py:16 | Ran `core.rank` with the default weights and with ease only: the first ask changes from A5 to A7. All weights at zero gives 422.
- "Limit: impact, effort and confidence are ratings typed into the data, and more partners stop adding to the score once an ask has seven." | src/agrd/core.py:17 | Added 1 to 7 partners to A4 (it starts at 5): rank 5, then 3, and unchanged from 2 extra partners on. The largest partner count in data.py is 7.
- "The ask climbs from sixth place to third, and moves from April to March." | src/agrd/core.py:34 | Browser: A4 starts at rank 6 in April; after one press rank 5, still April; after two presses rank 3, in March.
- "The plan does not overbook a month." | src/agrd/core.py:54 | Ran `core.plan` at 1, 2, 3, 4, 5, 6 and 8 weeks a month; no month went over. test_plan_never_exceeds_monthly_capacity_and_defers_the_rest passes.
- "At four weeks a month, a five-week ask is deferred even though June is empty." | src/agrd/core.py:60 | Ran `core.plan` at 4 weeks: A1 and A6 (5 weeks each) are deferred and June holds nothing.
- "The line under the plan now starts with "Deferred" and lists four asks that no longer fit." | src/agrd/core.py:60 | Browser at 3 weeks: A5, A1, A4, A6 deferred. Also tried 6561 combinations of partner counts: always four at 3 weeks, none at 6.
- "An integration that lacks the control is turned down." | src/agrd/core.py:98 | Ran all 5 policies against all 6 integrations: 6 pairs supported, the other 24 refused with alternatives.
- "Limit: an integration that can only report is still accepted when the policy needs no more than that." | src/agrd/core.py:104 | P4 with identity and P5 with cloud logs return supported, enforcement point "reporting only", and a line that starts with Gap.
- "An agent call has to pass four tests." | src/agrd/core.py:114 | Browser: Run 4 sample calls gives 1 allow and denials P1, P2, P4. An unknown agent is denied too (test_runtime_check).
- "A path that starts inside the scope and climbs out with two dots is still allowed." | src/agrd/core.py:122 | check_call('release-agent', 'read_file', 'repo/src/../secrets') returned allow.
- "Three are denied, each for a different reason, and all four land in the Audit record." | src/agrd/static/index.html:59 | Browser: four rows in the audit record.

## Not run

- The Try it steps on the live address: this session's network refuses it. The same steps were done in a browser on the local copy, and the results in the README come from there.

## Pictures

- `docs/main.webp`: pending. Screen to take: the Roadmap tab at 1360 px with default sliders.
- `docs/after.webp`: pending. Screen to take: the Policy to control tab after Translate and Run 4 sample calls.

## Unsure

- None.
