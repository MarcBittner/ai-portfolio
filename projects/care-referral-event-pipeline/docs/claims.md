# Claims checked for the README

- "Some identifiers are masked before the first event is written." | src/care_referral_pipeline/pipeline.py:113 | redact() left "415.555.0142", "SSN 078 05 1120", a name and an email unchanged; an alias holding a phone number was stored as typed
- "A resend with the same key does not create a second referral." | src/care_referral_pipeline/pipeline.py:106 | pressed Send it again on the live demo: duplicate, event count unchanged
- "A routed program is logged with the rule that fired." | src/care_referral_pipeline/pipeline.py:67 | read the log on the live demo; pytest test_no_match_goes_to_human_review passed
- "A failing stage is retried, then parked." | src/care_referral_pipeline/pipeline.py:137 | Submit with a timeout on the live demo showed StageRetried; pytest dead letter test passed
- "The log can rebuild a referral's status." | src/care_referral_pipeline/pipeline.py:173 | pressed Replay on the live demo: match
- "Patterns search the note for dashed SSNs, phone numbers like 415-555-0142, dates like 1947-03-02 from 1900 to 2099 and member numbers of 10 to 16 digits that pass a checksum." | src/care_referral_pipeline/pipeline.py:15 | read the four patterns; redact() left dotted and spaced forms unchanged
- "an SSN with area 000, 666 or 900 and up, group 00 or serial 0000 is left as typed." | src/care_referral_pipeline/pipeline.py:29 | read ssn_ok()

## Not run

- `.venv/bin/uvicorn` on port 8080: the steps were run on the live demo; install and tests in a copy of the folder.

## Pictures

pending

## Unsure

nothing
