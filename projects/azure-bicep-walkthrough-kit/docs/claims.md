# Claims

- "The findings come from code, not the model." | src/azure_walkthrough/review.py:100 | live page lists 14 findings before any model call
- "`review.py` produces them." | src/azure_walkthrough/explain.py:42 | read explain()
- "Limit: in a reply, a figure of two digits or more must appear in the facts, but single digits and number words pass." | src/azure_walkthrough/explain.py:24 | stub "Port 2222" rejected; "Nine hundred hosts can reach port 7." shown
- "Troubleshooting applies network rules in priority order." | src/azure_walkthrough/ops.py:40 | test_nsg_first_match_by_priority passes
- "Limit: it reads the first security group, and one source prefix per rule; the review findings do not weigh priority." | src/azure_walkthrough/ops.py:40 | read effective_inbound()
- "Roles are checked for blob data actions." | src/azure_walkthrough/ops.py:80 | test_contributor_cannot_read_blobs passes; live 403 scenario
- "Limit: it holds eight roles, and others are unknown." | src/azure_walkthrough/review.py:11 | read ROLES
- "A finding points at a template line." | src/azure_walkthrough/review.py:96 | test_finding_cites_the_line_of_the_property passes
- "Limit: it reads a subset of Bicep; a loop or condition on a resource gives an error, and some modules are skipped." | src/azure_walkthrough/bicep.py:240 | parsed a loop, a condition and a module
- "It reads 9 resources and lists 14 findings." | src/azure_walkthrough/review.py:100 | live page step 1
- "A deny rule at priority 200 is read before the allow rule at 300." | src/azure_walkthrough/samples.py:1 | live page step 3 table
- "With the slow nightly job selected, you see CPU peaking at 41% while the disk is at 100% of its IOPS cap." | src/azure_walkthrough/ops.py:17 | live page step 4
- "a thin answer scores 0.2 and lists what it missed." | src/azure_walkthrough/training.py:51 | live page step 5
- "Press **5. Training records and grading**: a thin answer scores 0.2 and lists what it missed." | src/azure_walkthrough/training.py:51 | live page step 5
- "Sixteen rules for security, reliability, performance and scalability, each with a fix" | src/azure_walkthrough/review.py:30 | len(RULES) is 16
- "**Eval:** 80 generated templates, most with an injected fault, scored by rule with a gate of 0.95 precision and recall." | src/azure_walkthrough/evaluate.py:56 | live page step 6: PASS

## Not run

- The Run it block was not run as written; tests ran in a shared scratch virtual environment.

## Pictures

pending

## Unsure

none
