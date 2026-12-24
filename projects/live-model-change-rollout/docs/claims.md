# Claims in the README and what backs them

- "It shows that the plain diff would delete the whole table, about 240,000 rows, and that 97 rows hold values that are not numbers, such as `n/a` and `1,024`." | src/feed.rs:87, src/feed.rs:103 | counted by hand for events 1 to 240,000: 39 divide by 6007, 47 by 5003, 11 by 20011, none by two of them, sum 97; the page showed `n/a` 47, `1,024` 39, empty text 11
- "Read the result: events stored equal rows in the table plus rows set aside, with 0 missing and 0 doubled." | tests/live.rs:369, tests/live.rs:117 | cargo test: one row deleted and another inserted twice show as 1 missing and 1 doubled; the guided path in a container with 256 MB ended at 240,660 = 240,554 + 106
- "It also catches what ClickHouse changes without an error, such as `300` stored as `44` in a smaller type, or 30 February turned into 2 March." | tests/live.rs:293, tests/live.rs:307 | cargo test: MODIFY COLUMN on a real server stored 44 and 2026-03-02, and the rule for a value that fits refuses both kinds
- "**It asks where a diff cannot know, and it can only ask about lookalikes.**" | tests/plan.rs:168, src/sqlgen.rs:30 | cargo test: a renamed column gives a question and no plan until it is answered
- "**A half copy stays in staging, unless a kill cuts the move itself.**" | tests/live.rs:117, tests/live.rs:196, src/rollout.rs:597 | cargo test: killed during the copy and at five moves; counts that do not add up start the copy again
- "**A swap needs matching rows, and the fingerprint is a hash.**" | tests/live.rs:141, src/rollout.rs:764 | cargo test: with one row deleted from the copy the swap did not happen, and the sort order of the live table was unchanged
- "Each browser gets its own database, up to five at a time." | src/main.rs:11 | seven visitors at once against the container: five got a table, two were asked to try again
- "**Tests:** 18 run against a real ClickHouse, most of them rollouts with events arriving." | tests/live.rs:97 | cargo test --release --test live: 18 passed
- "The copy is held to 60,000 rows a second." | src/rollout.rs:21 | read in the code: max_execution_speed of the copy statement
