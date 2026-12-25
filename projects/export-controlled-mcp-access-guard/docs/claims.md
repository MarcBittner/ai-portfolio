# Claims

- "The model proposes, code decides." | src/mcpguard/kit.py:52 | live demo and pytest test_model_answer_is_validated
- "A proposal is compared with the current grant and the data class rules, and a failed check blocks it." | src/mcpguard/domain.py:126 | read validate(); python -m mcpguard.evaluate, guard 7/7
- "A looser proposal is blocked." | src/mcpguard/domain.py:128 | live demo risky change blocked
- "It may not raise access, widen rows, lower audit, turn redaction off or extend the lifetime." | src/mcpguard/domain.py:128 | evaluation guard cases
- "A blocked change cannot be approved." | src/mcpguard/api.py:91 | live demo: Approve on the blocked change returned the error
- "It works without a model." | src/mcpguard/kit.py:85 | pytest test_model_unreachable_falls_back_to_rules
- "Rules: when access is granted, export-controlled data needs a US person, confidential and export-controlled data is read-only, contractors get assigned rows of it, personal identifiers need redaction, and each data class has a lifetime limit of 4 to 720 hours. Also when access is granted, internal data needs a metadata audit level, and confidential and export-controlled data need a full one." | src/mcpguard/domain.py:67 | read analyze() and the limit tables
- "Privacy: the prompt includes the requester's role and US-person answer, the source and the current grant." | src/mcpguard/domain.py:162 | read prompt()
- "The page lists five blocking findings." | src/mcpguard/domain.py:67 | live demo: Blocking findings 5
- "Four sample requests, with fields you can edit" | src/mcpguard/domain.py:39 | counted SCENARIOS
- "The limit: the policy block rounds the lifetime to whole hours, so 3.6 hours reads as 4." | src/mcpguard/domain.py:179 | read render(): the format is .0f

## Not run

- The live-demo steps listed below were done by the earlier session of this batch. The session that finished the batch could not reach the live address (its network refuses the host).
- All five Try it steps were done on the live demo.
- The Dockerfile was not built. No model gateway was run locally.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
