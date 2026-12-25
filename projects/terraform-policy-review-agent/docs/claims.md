# Claims

- "The model narrates, the rules judge." | src/tfpolicy/policies.py:139 | TestClient: plan with s3:* on * and with split CIDRs and port 0-0 gave no findings
- "Some invented numbers drop the note." | src/tfpolicy/llm.py:42 | grounded(): "port 4" rejected, "three ports 3389" rejected, words kept
- "Apply waits for approval." | src/tfpolicy/session.py:104 | POST apply on unapproved IAM fix gave 409; live button greyed out
- "Agents get a review tool, not an approve tool." | src/tfpolicy/mcp.py:11 | POST /mcp tools/list gave review_plan and list_policies
- "Five findings appear, ranked by a computed priority, with 23 resources listed beside them." | src/tfpolicy/data.py:60 | main_plan() has 23 resource changes; live page showed 5
- "It is refused: encrypting it replaces the database, which touches 4 resources, and the limit is 3." | src/tfpolicy/policies.py:18 | live page message
- "Sessions live in memory, at most 200, oldest dropped first." | src/tfpolicy/session.py:16 | read
- "Uploads are capped by the declared request size at 500 KB and at 2,000 resources." | src/tfpolicy/api.py:19 | read api.py and plan.py
- "Each analysis allows 30 explanations." | src/tfpolicy/api.py:20 | read
- "Entries are chained by SHA-256 hash and kept in memory." | src/tfpolicy/session.py:66 | live Audit tab showed hash and prev
- "A wide fix blocks approval." | src/tfpolicy/policies.py:18 | live page and POST approve: database fix refused at 4 of limit 3; a plan naming it through depends_on only was not counted

## Not run

- none

## Pictures

- pending

## Unsure

- none
