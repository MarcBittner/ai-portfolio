# Claims

- "The four cards show 4.4% (agreed), 9.4% (Finance), 2.8% (Growth) and 9.0% (Product)." | src/famchurn/analysis.py:27 | live page: Reset sample data, read the four cards: 4.4%, 9.4%, 2.8%, 9.0%
- "Phones set up after 7 days show churn of 12.0% in November, up from 9.1%." | src/famchurn/analysis.py:60 | live page: Phone set up table, after 7 days row: October 9.1%, November 12.0%
- "One SQL file decides whether an ended subscription is a lost family." | src/famchurn/sql/marts/10_fct_subscription_ends.sql:1 | read the three marts; pytest test_pause_plan_change_and_return_are_not_churn passed
- "It marks a pause, a plan change, or a new start within 14 days as not churn, and the agreed number is built on that table." | src/famchurn/sql/marts/10_fct_subscription_ends.sql:5 | same test: only the plain cancellation counted as lost
- "A load that fails a blocking check is not published." | src/famchurn/warehouse.py:53 | built loads with a repeated id, price 0, end before start, and each of the five tables cut to 79%: all blocked; 81% published; a price of 1 cent published
- "Blocking checks cover repeated subscription ids, a price of zero or less, an end date before the start, and a source with under 80% of the rows of the last good load." | src/famchurn/warehouse.py:48 | same run as above
- "Each group gets a 95% Wilson range, and a group with fewer than 20 lost families is marked as few." | src/famchurn/analysis.py:82 | live page, How they heard of us: pharmacy partner (12) and referral (13) marked few, search (22) not
- "The change is split into group size and group rate." | src/famchurn/analysis.py:81 | ran why() for the four dimensions: the two parts add up to the change
- "For April to October 2026 signups, the share still a customer one to six months later" | src/famchurn/analysis.py:135 | read cohorts(); live page table stops at Oct 2026
- "Runs a good or broken load, shows the checks for the latest run and lists the last 8 runs" | src/famchurn/warehouse.py:80 | read _log, which keeps 8 runs
- "The history is invented and short, with new families signing up from April to November 2026." | src/famchurn/seed.py:7 | read MONTHS in seed.py

## Not run

- The Dockerfile was not built; the commands under Run it were run in a fresh virtual environment with Python 3.13, not 3.11.

## Pictures

- Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
