# Claims behind the README

- "It reads the plan, not the code." | src/main/java/dev/changereview/Plan.java:13 | posted plan JSON to /api/review; "{}" and non-JSON got 400
- "The limit: a resource type that no rule names passes with no finding." | src/main/java/dev/changereview/Standards.java:28 | posted an aws_lambda_function: Approve, no findings
- "The same input gets the same verdict." | src/main/java/dev/changereview/Review.java:14 | read the rules: plain Java over the plan; the sample plan gave the same 8 findings as CHG-214, live and locally
- "The limit: the account and tier you send are part of the input, and they change which rules apply." | src/main/java/dev/changereview/Change.java:12 | a table replacement with account=staging: Approve
- "Some findings have no automatic fix." | src/main/java/dev/changereview/Review.java:35 | fetched CHG-214, 219, 221, 224 with fixed=true: OBS-01, DATA-03, DR-01 and EKS-03 remain
- ""Approve" means no blocking or change rule fired, not that the change is safe." | src/main/java/dev/changereview/Review.java:26 | posted SSH open over IPv6, a security group rule resource and a role policy with full access: each got Approve
- "Standards: The 15 rules, the reason for each and which queued changes break it" | src/main/java/dev/changereview/Standards.java:28 | /api/standards returned 15 rows, live and locally
- "Verdicts: one blocking finding gives "Blocked", otherwise one change finding gives "Changes requested"." | src/main/java/dev/changereview/Review.java:26 | read the branch; CHG-214 fixed gave Changes requested, CHG-224 Approve with notes
- "It exits 0 only for "Approve"." | bin/review-plan.sh:8 | ran the script: sample plan exited 1, "{}" exited 2, an address with no listener exited 2

## Not run

- docker build: no Docker daemon here. The README does not print it.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
