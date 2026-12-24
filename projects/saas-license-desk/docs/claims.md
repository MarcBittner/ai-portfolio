# Claims

- "This app checks every seat in twelve apps against the staff roster, lists what to revoke or fix, adds up the saving, and estimates what new hires would cost." | src/saas_desk/core.py:89 | read reconcile()
- "**Plain rules, no model.**" | src/saas_desk/core.py:87 | read core.py: no model call anywhere
- "**Leave is not treated as dormant.**" | src/saas_desk/core.py:102 | test_leave_is_not_a_finding
- "The limit: the demo's date is fixed, so idle days do not grow." | src/saas_desk/data.py:6 | read days_since()
- "**Only seat findings can be reclaimed.**" | src/saas_desk/core.py:208 | test_reclaim_refuses_non_seat_finding
- "**Unmatched requests are labelled.**" | src/saas_desk/core.py:271 | test_triage_and_unmatched_is_labelled
- "The limit: keywords match inside any text, so "I lost my password" is filed as a lost laptop." | src/saas_desk/core.py:263 | run: "I lost my password" gave lost-device P1
- "The demo state is shared by all visitors." | src/saas_desk/core.py:76 | read core.py: one module-level state
- "An id from an old list, or an old page on a shared demo, can reclaim a different seat." | src/saas_desk/core.py:154 | posted F01 twice: two different seats removed
- "You see 42 findings and $754.68 a month that could be reclaimed." | src/saas_desk/core.py:157 | live after reset: 42 findings, $754.68
- "Enter 34 and Slack also changes price tier." | src/saas_desk/core.py:11 | run forecast: no tier note at 33, Slack at 34

## Not run
- `git clone` in Run it: the repository was already checked out; the other commands were run in a copy of the folder.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure
None.
