# Claims checked for the README

- "Reading about vector search is rated \"claimed\", and SQL \"not discussed\"." | src/gate/domain.py:37 | the live demo's first matrix showed both.
- "No skill is rated \"demonstrated\"." | src/gate/domain.py:54 | built the matrix on the live demo: 0 of 5.
- "Six invented interviews, one of them with nothing to rate" | src/gate/domain.py:54 | counted CASES; the dropped call abstains.
- "Six wrong matrices that the checks reject" | src/gate/domain.py:210 | ran python -m gate.evaluate: six bad proposals rejected.
- "Approve or reject decisions, which change nothing outside the app" | src/gate/api.py:98 | read decide().
- "Phrase patterns derive a rating from the transcript, and a model matrix with a different rating is rejected." | src/gate/domain.py:167 | read verify(); pressed the reading-as-doing button on the live demo.
- "The quoted text is matched against a candidate line that mentions the skill, ignoring case and reading most punctuation as a space." | src/gate/domain.py:164 | read verify().
- "Rows marked \"not discussed\" are not checked for a quote." | src/gate/domain.py:158 | a proposal with an invented quote on such a row passed check().
- "Each run of digits in it must appear somewhere in the transcript, line numbers included." | src/gate/domain.py:171 | a summary saying 8 clusters passed; the invented 12 is rejected.
- "In a matrix, a skill with no matching candidate line is \"not discussed\" and becomes a question." | src/gate/domain.py:101 | read truth() and plan().
- "an engineering role with five skills and a customer success role with three." | src/gate/domain.py:27 | read ROLES.
- "Code runs the same checks on a model matrix as on the rules' matrix." | src/gate/engine.py:54 | read run(): both go through check().

## Not run

Nothing in Try it was skipped.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp later.

## Unsure

Nothing.
