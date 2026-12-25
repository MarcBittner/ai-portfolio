# Claims

- "The verdict comes from rules." | src/ehr_sync/diagnose.py:55 | ran each receiver fault with no model; verdicts stale_secret, duplicate_side_effect, out_of_order
- "The rules read the delivery log and name the fault; the model is not asked." | src/ehr_sync/diagnose.py:55 | same runs
- "A model diagnosis that cites an unknown event id made of evt_ and digits is replaced." | src/ehr_sync/diagnose.py:119 | fake reply citing evt_999 was replaced
- "The limit: a reply that cites no event, or writes an id another way, passes if it has that word, and numbers are not checked." | src/ehr_sync/diagnose.py:119 | fake reply "Your secret is fine; nothing is wrong, 500 events ok." was kept; a second reader had EVT_999 kept
- "A model kickoff note is checked for new numbers and for the integration type." | src/ehr_sync/plan.py:89 | fake reply "fhir for 99 people" was replaced
- "A note that fails is replaced." | src/ehr_sync/plan.py:91 | same run
- "The limit: numbers are compared as runs of digits and commas, so some new ones pass, as do numbers written as words." | src/ehr_sync/plan.py:87 | read the sets; a second reader had "7 engineers" kept for an HL7 agency
- "A record that cannot be mapped is stopped with its reason." | src/ehr_sync/ehr.py:104 | opened 2 Map EHR visits: three records rejected with reasons
- "The limit: a missing zone is assumed to be UTC-8, the same offset for every agency." | src/ehr_sync/ehr.py:10 | read the constant; two records showed the warning
- "The query box takes one statement that starts with SELECT, on a read-only connection." | src/ehr_sync/sandbox.py:148 | DELETE, UPDATE, PRAGMA and a second statement raised an error
- "Other statements are refused, and so is a semicolon inside the query." | src/ehr_sync/sandbox.py:143 | same calls
- "The limit: at most 50 rows come back." | src/ehr_sync/sandbox.py:158 | read fetchmany(50)
- "A failed delivery is tried up to four times." | src/ehr_sync/sandbox.py:23 | stale_secret run showed attempts 1 to 4
- "Scores the rules on hand-labelled logs and records" | src/ehr_sync/evaluate.py:24 | opened 5 Eval: 12 of 12 logs, 8 of 8 records

## Not run

- The live address is refused by this session's network. The Try it steps were run in a browser against a local `./run.sh serve`.
- No real model gateway was used; replies were faked. The Docker image was not built.

## Pictures

Pending. Not taken by me.

## Unsure

Nothing kept that I could not check. Seen but not described: the column "cancellations applied" on screen 3 shows 0 in every run, because the page reads a field the server does not send.
