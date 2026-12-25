# Claims, for the reviewer

Everything was run on a local copy with Python 3.11, because this session's network blocks the live address. "Browser" means Chromium against that local copy.

- "It is blocked with five findings, each with its SOC 2 and HIPAA reference." | src/release_evidence/gate.py:158 | Browser after a reset: "5 finding(s)"; four from the plan, one vulnerability.
- "Evidence is written by the check itself." | src/release_evidence/app.py:102 | Browser: after three gate runs, one patch and one approval there were 20 records (3 x 6 + 2).
- "One gate run adds six records, one per control it checks, pass or fail." | src/release_evidence/gate.py:12 | CHECKED lists six controls; the first gate run in the browser wrote records 1 to 6, three of them pass before the fix.
- "Limit: pressing the Terraform fix adds no record, and a restart or reset clears the list." | src/release_evidence/app.py:109 | The 20 records above hold none for the fix. `POST /api/reset` empties the list.
- "An edited record shows up." | src/release_evidence/ledger.py:30 | Edited a record, and removed one from the middle: verify returned the first bad number both times. test_edited_record_is_detected passes.
- "Limit: deleting the newest records, or recalculating each hash after the edit, is not noticed." | src/release_evidence/ledger.py:37 | Popped the last of three records: verify returned None. Edited record 2 and recomputed hashes 2 and 3: None again.
- "An accepted risk runs out." | src/release_evidence/gate.py:136 | test_accepted_risk_stops_blocking_until_it_expires passes. API: 31 days and a 5-letter reason are refused with 422, 30 days accepted.
- "Limit: a gate that has already passed is not run again when the date goes by." | src/release_evidence/app.py:121 | Accepted a risk for 1 day, passed the gate, moved the app's clock 5 days on: the finding blocks again, yet approval still went through (200). A new gate run then failed.
- "The author's name is refused as approver." | src/release_evidence/app.py:123 | Browser: the author's name gives "The author of a change cannot approve it". The test tries lower case with outer spaces.
- "A second space inside the name gets past it." | src/release_evidence/app.py:123 | API: the author's name in lower case with two spaces inside was accepted and the release went out.
- "The gate reads the plan, not the source files." | src/release_evidence/gate.py:120 | Ran the command on the sample plan saved as JSON: six BLOCK lines with the full vulnerability list, exit 1.
- "Limit: it knows seven resource types." | src/release_evidence/gate.py:40 | Counted the types named in check_resource: database, bucket access block, ingress rule, two access policy types, task definition, log group.
- "It misses rules open to the internet over IPv6, and rules written inside a security group." | src/release_evidence/gate.py:87 | check_resource on an ingress rule with cidr_ipv6 ::/0 on port 22, and on an aws_security_group with an open inline rule: no findings.

## Not run

- The Try it steps on the live address: this session's network refuses it. The same steps were done in a browser on the local copy, and the results in the README come from there.

## Pictures

- `docs/main.webp`: pending. Screen to take: Releases after Reset sample data and Run security gate.
- `docs/after.webp`: pending. Screen to take: Audit evidence after the whole Try it path, with Verify records pressed.

## Unsure

- None.
