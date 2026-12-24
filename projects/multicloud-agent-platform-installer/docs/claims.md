# Claims

- "Files are generated, never applied to a cloud account." | src/refenv/engine.py:9 | read the code: files are returned as text; no cloud or process call
- "Press **Build**. The **Findings** tab shows 4 problems: no image tag, no resource limits, no health path, and a bill over budget." | src/refenv/checks.py:25 | Chromium: after Read the brief and Build, 4 problems
- "Three clouds cost $668.44 a month against a $600 budget." | src/refenv/cost.py:45 | Chromium, Cost and uptime tab
- "The proposed two cost $392.68." | tests/test_core.py:1 | Chromium, Cost and uptime tab: AWS + GCP $392.68
- "The model only fills gaps in the brief." | src/refenv/intake.py:91 | stand-in reply for a field the rules had read: rules value kept (tests/test_core; read the loop)
- "Limit: the number can come from anywhere in the brief, so it can land in the wrong field." | src/refenv/intake.py:63 | brief "5 services, 900 users": model replicas 5 and budget 900 accepted
- "A note with an unknown figure is replaced." | src/refenv/llm.py:91 | stand-in reply "$999": template shown
- "Limit: "a million dollars" passes, as does a real number in the wrong place." | src/refenv/llm.py:41 | stand-in reply "It costs a million dollars.": kept
- "The fixed spec is checked again." | src/refenv/fixes.py:57 | read the code; Chromium listed IMAGE_TAG_UNPINNED as still left
- "Limit: an image tag has no automatic fix, and secrets are spotted by the variable's name, so DB_PWD is missed." | src/refenv/spec.py:12 | env DB_PWD: no finding
- "It picks the cheapest set of clouds that meets the uptime target and the budget." | src/refenv/cost.py:93 | tests/test_core cheapest subset
- "Limit: it assumes clouds fail independently." | src/refenv/cost.py:67 | read the product of failures
- "Unknown fields are refused, and a brief over 4,000 characters is refused." | src/refenv/api.py:25 | tests: bogus field rejected, 5000-character brief 422
- "Data: the eval uses six stored scenarios and five labelled briefs." | src/refenv/data.py:28 | python -m refenv.evaluate: exit 0
- "It can add a few listed fields that the text rules missed." | src/refenv/intake.py:95 | stand-in replies filled missed fields
- "It picks the cheapest set of clouds that passes the uptime and budget checks." | src/refenv/cost.py:93 | read cheapest_subset
- "Limit: uptime is rounded before the check, so a set a hair under the target passes." | src/refenv/cost.py:80 | second reader ran the four-nines scenario: 99.98996 passed 99.99
- "It can also pick a cloud the spec did not list, and if no set passes, the clouds stay." | src/refenv/fixes.py:30 | spec listing aws with 99.99 target got gcp+azure; budget 50 kept all three
- "It uses a figure for each cluster, which depends on replica count and tier, and with more than one cloud a figure for DNS failover." | src/refenv/cost.py:66 | read the formula
- "A model's note is checked against the computed facts." | src/refenv/llm.py:37 | stand-in reply "$999": template shown

## Not run

- The live address: this session's network refuses the host. The Try it steps were done on a local copy in Chromium.
- A real model gateway: replies were set by replacing the request function.
- The Dockerfile was not built. Python 3.13 was used, not 3.11.
- The generated infrastructure and chart files were not applied to any cloud or cluster.

## Pictures

Pending, added later by a script: docs/main.webp, docs/after.webp.

## Unsure

- Nothing kept that was not tried or read in the code.
