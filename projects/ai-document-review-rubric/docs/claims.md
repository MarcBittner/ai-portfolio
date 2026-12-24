# Claims

- "Code finds the problems, the model writes them up." | src/docreview/evaluate.py:11 | pytest and eval passed
- "The model's citations are checked." | src/docreview/llm.py:27 | live page feedback showed finding ids checked; read the rule
- "The reviewer is scored against labels." | src/docreview/data.py:248 | read build_cases; eval run printed 60 cases
- "A weaker reviewer is blocked." | src/docreview/gate.py:8 | docreview eval for the three reviewers: v1 blocked, v2 pass, v3-fast blocked
- "The false-claim check is a short list." | src/docreview/checks.py:38 | read the six patterns
- "A model only phrases feedback when asked, from the first five findings." | src/docreview/llm.py:56 | read

## Not run

- None of the five Try it steps: walked on the live address with Chromium on 2026-12-24.

## Pictures

- Pending, a script adds them.

## Unsure

- Nothing.
