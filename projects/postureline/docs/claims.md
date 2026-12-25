# Claims

- "The gate fails while the free-text claim note counts as sensitive and has no masking rule." | src/postureline/scanners/warehouse.py:54 | live page: FAIL on CLAIMS.CLAIM_NOTE; stubbed empty labels: pass
- "The grade is F with 25 out of 100, from problems such as open databases and weak certificates." | src/postureline/fingerprint.py:58 | live page and local scan: F 25, 13 findings
- "It shows where the grade would move, from F 25 to D 59, if some top risks were closed." | src/postureline/scan.py:69 | live page: F 25 to D 59
- "| CI gate | On the Warehouse tab: fail while a sensitive column lacks a masking rule |" | src/postureline/scanners/warehouse.py:113 | read _gate: direct and quasi columns only
- "| Compliance crosswalk | The same findings shown under six rule frameworks |" | src/postureline/controls.py:137 | live page shows six framework cards
- "A model does two jobs: it names the kinds of personal data in the claim notes, and it writes the report." | src/postureline/classify.py:167 | searched for llm.complete: classify.py and narrative.py only
- "**Code does the scoring.**" | src/postureline/posture.py:36 | read score_for and posture
- "Severity, the score and pass or fail come from fixed rules." | src/postureline/posture.py:36 | read scanners, posture.py and controls.py
- "**Only listed data types are kept.**" | src/postureline/classify.py:70 | read _parse_phi: filtered by PHI_TYPES
- "The limit: a reply such as plain prose leaves no labels, so the column counts as not sensitive and the gate passes." | src/postureline/classify.py:173 | stubbed the model to reply "I cannot help": gate pass True
- "A reply with no `summary` field, no listed risk or no `remediation` field gives way to a report built by code." | src/postureline/narrative.py:173 | read _parse
- "The limit: the model's wording and numbers are not checked, it may leave out a serious finding, and some oddly shaped replies fail the request." | src/postureline/narrative.py:163 | read _parse: no comparison with findings; a non-object risk item has no .get
- "The limit: the server accepts what the request sends, so a caller can relabel the notes in its own result." | src/postureline/classify.py:135 | scan.run with client_classify {"CLAIMS.CLAIM_NOTE": []}: gate pass True
- "The clinical and financial rules return the value unchanged." | src/postureline/warehouse_policy.py:39 | read the generated DDL on the live page
- "**Score:** 100 divided by one plus the penalty over 30. Critical counts 10, high 6, medium 3 and low 1." | src/postureline/posture.py:36 | read SEVERITY_WEIGHT and score_for
- "**Frameworks:** SOC 2, HIPAA, ISO 27001, NIST 800-53, NIST 800-171 and CMMC, over seven controls." | src/postureline/controls.py:103 | GET /health: controls 7, frameworks 6
- "**Export fault:** findings that share a rule ID are exported with one host's title and details." | src/postureline/evidence.py:23 | read bundle(): findings keyed by rule id

## Not run

- The browser Ollama path: no local model here.
- The generated SQL and Terraform: no warehouse account.

## Pictures

- docs/main.webp and docs/after.webp: pending, added later by script.

## Unsure

- The live report may be written by the gateway or by code, so its wording is not described.
