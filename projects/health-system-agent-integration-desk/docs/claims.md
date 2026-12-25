# Claims checked

- "The four system tools only read." | src/hsdesk/agent.py:18 | read the four get_ functions; local run showed the four calls
- "Rules name the cause." | src/hsdesk/agent.py:51 | local run: first patient authorization expired, third address mismatch
- "They are tried in a fixed order: shipped, unsigned, not eligible, authorization expired, missing diagnosis, address mismatch." | src/hsdesk/agent.py:51 | read
- "Approval needs the proposed role." | src/hsdesk/api.py:93 | local run: wrong role refused, care coordinator logged
- "Traces are partly masked." | src/hsdesk/agent.py:12 | local run: patient numbers masked, addresses shown
- "The patient number in each call is masked, and a masking step replaces phone numbers like 555-0101 in results." | src/hsdesk/agent.py:12 | local run showed P-***1; read redact()
- "The log is chained." | src/hsdesk/audit.py:11 | pytest test_audit_chain_detects_tampering passed
- "Each row after the first holds a hash of the row before it." | src/hsdesk/audit.py:12 | read
- "Six refills to investigate, and a proposed fix for the stuck ones" | src/hsdesk/systems.py:5 | local run showed six
- "Seven checks, four of them blocking" | src/hsdesk/engagement.py:12 | local run showed 4 of 7 confirmed
- "Six phases with a deliverable for each" | src/hsdesk/engagement.py:3 | read PHASES
- "Data: six refills, one of which has already shipped. The date in the app is fixed at 2026-12-14." | src/hsdesk/systems.py:3 | read
- "Sessions: each page load is a new session in memory, with at most 200 kept." | src/hsdesk/api.py:16 | read

## Not run

- No live demo exists (the address answers 404), so the steps were run against a local copy.

## Pictures

Pending: taken later by a script.
