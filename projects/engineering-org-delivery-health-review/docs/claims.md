# Claims

- "**Code decides the verdict.**" | src/engineering_org_delivery_health_review/core.py:32 | Run the check on the guided cases on the live page
- "The rules set it before a model is asked." | src/engineering_org_delivery_health_review/api.py:65 | read; model reply is stored beside the verdict
- "**A missing fact gives needs-info.**" | src/engineering_org_delivery_health_review/core.py:35 | the abstain guided case on the live page
- "When a rule's field is absent or null, the verdict is needs-info, even if another rule fails." | src/engineering_org_delivery_health_review/core.py:35 | read check()
- "**Model citations are checked.**" | src/engineering_org_delivery_health_review/core.py:72 | live model reply with no id marked rejected, or with a failing id marked verified
- "**The model is asked about failures.**" | src/engineering_org_delivery_health_review/api.py:61 | read check route; pytest
- "The verdict, a row for each rule with its evidence, and a built-in explanation" | src/engineering_org_delivery_health_review/static/index.html:35 | guided cases on the live page
- "for block and review it quotes the reason and fix of the first three failing rules." | src/engineering_org_delivery_health_review/core.py:54 | read offline_narrative()

## Not run

- The image build from the Dockerfile.

## Pictures

pending

## Unsure

None.
