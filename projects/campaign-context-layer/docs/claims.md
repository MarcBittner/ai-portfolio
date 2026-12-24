# Claims: campaign-context-layer

Runs were local: the app from the Run it block with no gateway set, driven with a headless Chromium, and the tests on Python 3.13.18 and 3.11.18 (7 passed on both, a real dbt build included).

- "Seven tests on the cleaned tables, with failing rows counted" | src/campaigndesk/warehouse.py:103 | app: seven rows in the table, two of them with "1 failing" after the load
- "Meaning, joins, limits and metrics of the two published tables" | src/campaigndesk/warehouse.py:19 | app: two cards
- "The model picks from a list and does not write SQL." | src/campaigndesk/context.py:75 | stub model replies: "profit" rejected, an unknown dimension dropped, SQL text dropped; `test_a_model_cannot_invent_a_metric`
- "The model can still pick the wrong metric from the list." | src/campaigndesk/context.py:77 | stub model answered an open question with spend by week: accepted
- "A failed test holds the new week back." | src/campaigndesk/warehouse.py:107 | app: Held after the load, note not written; `test_bad_night_is_held_then_published_after_quarantine`
- "The published tables are replaced only when all seven tests pass." | src/campaigndesk/warehouse.py:106 | app: two of seven failed and the published week stayed; all passed after the quarantine and the week moved on
- "A night with spend 100 times too high was published." | src/campaigndesk/warehouse.py:31 | multiplied a night's spend by 100 and ran: held is false
- "Patient columns stop at the first layer." | dbt/models/silver/slv_referrals.sql:2 | added a patient_name column to the raw referrals table and ran: present in bronze, absent in silver and gold
- "A question with a patient's name in it got the overall total." | src/campaigndesk/context.py:11 | asked for referrals for a patient by an invented name: answered with total referrals
- "Each answer shows how it was made." | src/campaigndesk/context.py:112 | app: definition, SQL, limits and "word rules" under the first answer
- "Row counts for raw, cleaned and published tables. The rows set aside are listed under **Data quality tests**" | src/campaigndesk/web/index.html:103 | read the page script: the layers table has Layer, Model and Rows; after a load and a quarantine the status listed two rows set aside, one media and one referral
- "The app does not say when it does not know a client name." | src/campaigndesk/context.py:97 | asked for spend for five unknown names: answered each time, with no filter and no warning. "SPEND FOR  ACME HOSPITAL " and two unknown names at once did the same. A name with another split word in it, such as "Market Street Clinic", was split by market
- ""Spend for Acme Medical" gave the total for all clients, and "spend for Acme Hospital" gave one row for each known client." | src/campaigndesk/context.py:44 | asked both: one row, and three rows; "hospital" is a word for the client split in dbt/metrics.yml:29

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app.
- A real model behind the gateway: none here. Its replies were stubbed, and a gateway error fell back to the word rules.
- The Dockerfile: no Docker daemon here. The README does not print it.

## Pictures

- `docs/main.webp`, "An answer about cost per referral, with its definition, query and limits": opened the file, it shows all four.
- `docs/after.webp`, "Tonight's files on hold, with two failing tests": opened the file, it shows "Held" and two rows with "1 failing".

## Unsure

None.
