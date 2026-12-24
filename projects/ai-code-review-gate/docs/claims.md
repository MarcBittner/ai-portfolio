# Claims

- "Code decides the verdict." | src/review_gate/gate.py:17 | pytest passed; samples C-01 to C-08 reviewed offline
- "A model note is checked before it is shown." | src/review_gate/gate.py:42 | pytest note check tests; read the rule
- "Owned paths are not accepted on their own." | src/review_gate/rules.py:71 | live page C-07 was human review; a diff under src/auth/ was accepted
- "The rules are line patterns, not a parser." | src/review_gate/rules.py:30 | a SQL string built then run passed; a password in a .go file was accepted
- "Eight sample changes, some with a claim from the agent" | src/review_gate/samples.py:5 | read, C-01 to C-08
- "Rules: 18 of them, for security, correctness, tests, docs and change size, each with a reason and a fix." | src/review_gate/rules.py:29 | live page Show conventions listed 18
- "24 labelled snippets written next to the rules." | src/review_gate/evaluate.py:1 | live page check suite 24/24

## Not run

- None of the five Try it steps: all were walked on the live address with Chromium on 2026-12-24. The model did not answer there.

## Pictures

- Pending, a script adds them.

## Unsure

- Nothing.
