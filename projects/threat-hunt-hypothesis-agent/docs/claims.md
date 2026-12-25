# Claims

- "The queries are written ahead of time." | src/threat_hunt/agent.py:118 | read classify and start
- "Excluded hosts are refused." | src/threat_hunt/agent.py:37 | PAY-DB-01 and e-mail blocked; "PAY_DB_01" and "gmail" not caught but queries use the in-scope list
- "A run can be stopped." | src/threat_hunt/agent.py:141 | live Kill switch during a run
- "The exclusions are measured." | src/threat_hunt/detect.py:11 | live Promote to detection: draft 33% and tuned 0% false
- "Scores for seven hunts against the planted activity" | src/threat_hunt/evaluate.py:1 | live Eval table
- "Two hosts are reported. A third destination is set aside because all 18 hosts contact it." | src/threat_hunt/hunts.py:1 | live run
- "There are 12 planted intrusion items and 7 harmless look-alikes." | src/threat_hunt/data.py:40 | live Eval: seeded counts and 0 of 7
- "Run hunt is limited to 40 an hour for an address read from a request header, which a caller can set." | src/threat_hunt/agent.py:14 | read

## Not run

- none

## Pictures

- pending

## Unsure

- none
