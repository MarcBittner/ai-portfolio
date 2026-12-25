# Claims

- "Rules in code produce the findings." | src/stamp_auditor/checks.py:28 | pytest 9 passed; live audit
- "There are 21 of them, and the model is asked only to write." | src/stamp_auditor/checks.py:28 | counted the rule ids P1-P4, A1-A3, N1, K1, K2, D1-D6, O1, I1-I4; read explain.py
- "Limit: the fleet is a description you supply, and Azure is not read." | src/stamp_auditor/api.py:24 | read the code: no Azure client
- "Some checks look across customers." | src/stamp_auditor/checks.py:118 | live audit shows shared key and overlap findings
- "Shared subscriptions, keys and data stores, and overlapping address blocks, are found." | src/stamp_auditor/checks.py:118 | test_sample_fleet_planted_findings
- "Limit: names are compared as text, so a key id with an extra slash counts as another key." | src/stamp_auditor/checks.py:122 | added "/" to one key id: the shared-key finding went away
- "A new stamp is audited with the fleet before you see it." | src/stamp_auditor/onboard.py:64 | live page: 0 findings for the new stamp
- "It takes the first free /22 inside 10.20.0.0/16." | src/stamp_auditor/onboard.py:23 | live page: 10.20.16.0/22
- "Limit: nothing is deployed, and the Terraform is text." | src/stamp_auditor/onboard.py:32 | read render_terraform
- "A model figure of two or more digits is checked." | src/stamp_auditor/explain.py:28 | called valid() with "99 hosts": refused
- "If its digits are not among the facts, the built text is shown." | src/stamp_auditor/explain.py:52 | same, and read explain()
- "Limit: single digits and words are not checked, and a sign, comma or leading point is ignored." | src/stamp_auditor/explain.py:28 | called valid() with a number word: accepted; read numbers()
- "The drill adds up step times." | src/stamp_auditor/drill.py:22 | live drill: 190 min
- "Limit: the step times are inputs, and no failover happens." | src/stamp_auditor/drill.py:12 | read the code
- "You see 5 stamps, 13 findings, 7 of them high, and one clean customer." | src/stamp_auditor/fleet.py:72 | live page step 1
- "The new stamp has no findings and the fleet now counts 6." | src/stamp_auditor/onboard.py:64 | live page step 3
- "One customer's recovery takes 190 minutes against 120." | src/stamp_auditor/drill.py:22 | live page step 4
- "Automating two manual steps still leaves 135." | src/stamp_auditor/drill.py:14 | live page step 4
- "**Eval:** 101 generated cases." | src/stamp_auditor/evaluate.py:34 | live page step 5: 101 cases
- "Faults are planted for 13 of the 21 rules." | src/stamp_auditor/evaluate.py:13 | counted FAULTS
- "**Per stamp rules:** pipeline sign-in, client secret age over 90 days, shared runner, approval and scan gates, some standing privileged roles, emergency access account, public data store, key ownership and purge protection, zone redundancy, recovery region, replication lag, listed plan length, test older than 180 days and log forwarding." | src/stamp_auditor/checks.py:28 | read check_stamp

## Not run

- The Run it block was not run as written; tests ran in a shared scratch virtual environment.

## Pictures

pending

## Unsure

none
