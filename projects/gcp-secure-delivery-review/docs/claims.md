# Claims

- "**Code decides what passes.**" | src/gcp_foundation/advise.py:19 | blast() and planreview.review() return verdicts without a model; ./run.sh demo with no gateway prints them
- "The model writes the explanation text and no verdict." | src/gcp_foundation/explain.py:56 | read _ask: the reply is only the text field; a stubbed reply did not change blocked or passed
- "**A failing change is not approved.**" | src/gcp_foundation/api.py:125 | POST /api/approve net:close returns 422 and logs refused (tests, and the live page)
- "The limit: the page tells the server which changes are already applied, and a hand-made request can claim one that was never approved." | src/gcp_foundation/api.py:61 | POST /api/analyze with applied ["net:close:allow-pg-any"]: the open ingress finding is gone
- "**An unknown figure drops the explanation.**" | src/gcp_foundation/explain.py:46 | stub reply "It affects 9999 users.": source offline rules (model output rejected by validator)
- "A number of two or more digits that is not in the computed facts brings back the computed text." | src/gcp_foundation/explain.py:47 | same stub
- "The limit: only figures of two or more digits are compared, so a reply that repeats a known figure can still be wrong." | src/gcp_foundation/explain.py:47 | stub reply with "$0", "ninety nine percent", "Delete everything." and the figure 1,420 was shown
- "**Scores:** the generated setups and 100 labelled plans were written alongside the rules." | src/gcp_foundation/evaluate.py:1 | ./run.sh eval: 100 of 100 plans, passed
- "The limit: the plan rules match text line by line and can miss a risk." | src/gcp_foundation/planreview.py:51 | open-db sample with comment lines removed: pass

## Not run

- Nothing from Try it or Run it was skipped. Try it was done on the live demo, where the plan box was left ticked.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
