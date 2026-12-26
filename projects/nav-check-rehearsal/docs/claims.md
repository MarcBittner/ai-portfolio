# Claims in the README

- "The check, drafted from the client's text, misses 3 of 7 known errors, lets 4 fund-days pass without a test and raises 6 false alarms." | tests/test_plan_gate.py:55 | test_sample_story, and the same counts read on the page
- "A model may draft the check, and each value needs its quote." | src/navcheck/draft.py:189 | 14 bad model drafts in tests/test_config_draft.py, one good draft through a stand-in gateway in the browser
- "The page says who drafted the check." | web/src/App.tsx:229 | gateway unset, dead address and stand-in gateway
- "What the text leaves out stays out." | src/navcheck/draft.py:113 | test_what_the_client_did_not_say_stays_literal_and_is_listed
- "No model decides whether the check is ready." | src/navcheck/main.py:122 | test_pack_is_only_the_client_note_until_the_gate_opens
- "A visitor cannot send SQL." | src/navcheck/feeds.py:14 | test_class_name_cannot_reach_the_sql
- "**Databricks:** the SQL gave the same rows in a local Spark 3.5 as in DuckDB (`tests/spark_parity.py`, run by hand)." | tests/spark_parity.py:1 | 16 settings, 5120 rows, 0 different, Spark 3.5.5

## Not run
- The Databricks bundle on a workspace.
- The unmodified Dockerfile to the end: its downloads failed on the certificate of the build machine's network. A copy that only adds that certificate was built and run with 224 MB.
