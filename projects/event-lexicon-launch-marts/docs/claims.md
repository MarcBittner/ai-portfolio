# Claims and where they come from

- "The server sends the report only when the tests pass." | src/launchdesk/api.py:88 | release 1 answered report null with 4 failing tests; release 2 returned four rows
- "While a test fails, its answer holds no report." | src/launchdesk/api.py:88 | same run
- "Limit: this gate is in the app, and a plain dbt run still builds the report table." | src/launchdesk/project.py:82 | build() creates every model before tests run
- "A test fails when a booked seat has no sign-up event under the agreed name." | dbt/tests/signup_events_match_booking_service.sql:5 | failed on release 1, passed on release 2
- "Limit: it does not look for sign-up events that have no booking." | dbt/tests/signup_events_match_booking_service.sql:2 | read the left join from bookings
- "The mart withholds sign-up columns for small groups." | dbt/models/marts/mart_group_launch_by_employer.sql:18 | the smallest employer showed withheld
- "Limit: eligible and viewed counts are still shown, and a small attended count in a larger group is not checked." | dbt/models/marts/mart_group_launch_by_employer.sql:19 | read the case: it tests signed_up only
- "Under 11 sign-ups, the three sign-up and attendance columns are empty." | dbt/models/marts/mart_group_launch_by_employer.sql:17 | the smallest employer showed withheld in all three
- "A new event requirement is checked before it is added." | src/launchdesk/api.py:66 | the filled-in values were sent back in Chromium
- "The name, a list of banned properties and two required properties are checked." | src/launchdesk/rules.py:11 | read requirement_problems
- "Limit: a banned name must match the whole property name, so user_email passes." | src/launchdesk/rules.py:17 | requirement_problems returned nothing for user_email
- "To stay small, it runs them and the three test files on DuckDB and writes the unique and not null checks itself." | src/launchdesk/project.py:84 | read generic_sql and run_tests
- "A test compares its failing counts with those from dbt." | tests/test_desk.py:52 | pytest 7 passed, both releases
- "Limit: that test needs dbt installed." | tests/test_desk.py:58 | it runs the dbt next to the Python interpreter
- "It says Mixpanel shows 81 sign-ups while the booking service has 122 seats, and the table lists each fault." | src/launchdesk/web/index.html:92 | loaded the page in Chromium
- "Press Review model to see four notes on the sample SQL." | src/launchdesk/rules.py:77 | pressed the button: four notes
- "Below, the old sign-up table disagrees with the booking service on 7 of 14 days." | src/launchdesk/web/index.html:117 | read the text on the page
- "Added requirements are held in memory, seen by all visitors, and lost on restart." | src/launchdesk/api.py:17 | one module-level list
- "The lexicon stops at 20 events, and Reset restores the first three." | src/launchdesk/api.py:58 | pytest reset returned 3; read the cap
- "Data: generated from a fixed seed, with four faults in the first release: a wrong name on Android, a missing property and repeated sends on iOS, and typed health text on the web." | src/launchdesk/sample.py:47 | release 1 findings showed the four

## Not run

- The Try it steps on the live address: this session's network refuses that host. All five were run in Chromium against a local server.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later.

## Unsure

- None.
