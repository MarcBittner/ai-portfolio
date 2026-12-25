# Claims

- "This app runs that check against ten written rules." | src/clinical_ai_reference_architecture_review/core.py:7 | GET /health: rules 10
- "| Pick a case | Loads one of fifteen described features, with shortcut buttons for five |" | src/clinical_ai_reference_architecture_review/api.py:38 | GET /health: cases 15; live page shows five buttons
- "| Run the check | Shows the verdict and a line for each of the ten rules |" | src/clinical_ai_reference_architecture_review/core.py:33 | live page: ten rows
- "a person approves writes to clinical systems, and AI-assisted actions leave an audit record." | src/clinical_ai_reference_architecture_review/spec.json:61 | read spec.json: write_approval and audit_trail are block rules
- "**Code decides the verdict.**" | src/clinical_ai_reference_architecture_review/core.py:32 | read check(): no model call
- "With a fact missing and the rest well formed, the verdict is needs-info." | src/clinical_ai_reference_architecture_review/core.py:36 | check({"phi_deidentified": False}): needs-info
- "It is asked only when you tick the box and the verdict is block or review." | src/clinical_ai_reference_architecture_review/api.py:61 | read check(): engine llm and verdict block or review
- "**The model only explains failures.**" | src/clinical_ai_reference_architecture_review/api.py:63 | tests/test_api.py: not called for pass
- "**A rule number alone in brackets is compared with the failed rules.**" | src/clinical_ai_reference_architecture_review/core.py:72 | verify() with [R99] and with no id: rejected
- "The limit: the text is still shown, and claims or rule numbers written any other way are not checked." | src/clinical_ai_reference_architecture_review/core.py:72 | verify() with "R9" unbracketed and a false claim: valid
- "the number 1 counts as true, a fallback of `false` counts as present, and monitoring passes as text containing drift or a list with the item drift." | src/clinical_ai_reference_architecture_review/core.py:14 | check() with those three values: pass
- "some values of the wrong kind, such as a number for monitoring, fail the request." | src/clinical_ai_reference_architecture_review/core.py:16 | check() with monitoring 5: TypeError
- "**Privacy:** when the model is asked, the verdict, failing rules and their facts go to the gateway, with a visitor ID that is usually the caller's network address." | src/clinical_ai_reference_architecture_review/api.py:21 | read _visitor and build_prompt

## Not run

- A rejected model reply on the live page: the one tried was verified.

## Pictures

- docs/main.webp and docs/after.webp: pending, added later by script.

## Unsure

- None.
