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
- "A client name the app does not know is ignored, and you get the total for all clients. A name holding "hospital", "client" or "health system" splits the answer by known client instead." | src/campaigndesk/context.py:101 | asked for spend for an unknown client: no filter in the SQL

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app.
- A real model behind the gateway: none here. Its replies were stubbed, and a gateway error fell back to the word rules.
- The Dockerfile: no Docker daemon here. The README does not print it.

## Pictures

Pending: `docs/main.webp` (first answer) and `docs/after.webp` (after Load tonight's files).

## Unsure

None.
