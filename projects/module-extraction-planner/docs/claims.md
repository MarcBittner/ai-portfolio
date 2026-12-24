# Claims and where they come from

- "It has **No room**: it would push the Flood endorsement one week past its fixed date." | src/extraction/schedule.py:76 | pytest test_the_story_the_sample_tells; worked by hand: due week 10, ends week 11
- "The cut now fits the calendar, but the advice turns to **Not safe**: in 2 of 4 failures the policy is written twice, so one payment buys two months of cover." | src/extraction/advice.py:98 | pytest test_the_story_the_sample_tells; the same clicks in a browser; the update adds 1 month each time it runs
- "All five rows under **Outbox and key** are green." | src/extraction/drill.py:162 | pytest test_outbox_recovers_from_every_failure; counted five green cells in a browser
- "The advice changes to **Cut billing next.** and names the two items that end a week late." | src/extraction/advice.py:131 | cleared the box in a browser: Flood endorsement and Agent portal, 1 week each
- "What the log cannot prove" | web/src/Detail.tsx:33 | heading of the part, lists the gaps; pytest test_what_the_log_cannot_prove_is_a_gap
- "Every shared transaction, join and read that crosses the boundary, with its cost" | src/extraction/boundary.py:104 | pytest tests/test_boundary.py; every one in the log between tables that have an owner
- "Four ways to split a transaction against up to six cases, with the steps and the write counts" | src/extraction/drill.py:7 | pytest tests/test_drill.py; six with a row lock, else five
- "The cheapest design that survives every case in the table goes into the plan." | src/extraction/boundary.py:162 | tried to break it: 1 to 4 local and 0 to 4 remote tables, with and without a lock and a repeatable write; each shape has a design that passes
- "Otherwise a pause of half a second starts a new request." | src/extraction/log.py:15 | pytest test_requests_are_told_apart_by_id_or_by_a_pause
- "log and plan together may be 2 MB, the plan 100,000 characters." | src/extraction/main.py:20 | pytest test_too_large_is_refused_before_it_is_read and test_bad_input_says_where_and_what
- "Values in the SQL are replaced by `?` when it is read." | src/extraction/sql.py:69 | tried to break it with C:\, E'it\'s', 1_000 and 0xFF: pytest test_a_backslash_ends_a_plain_literal_but_not_an_e_literal
