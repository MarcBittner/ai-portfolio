# Claims behind the README

- "The plan comes from fixed rules, so the same text gives the same plan." | src/brief_plan/brief.py:154 | built the sample plan locally and on the live page: the same counts; no model or network call in brief.py.
- "A functional requirement gets a test that someone without the role is refused." | src/brief_plan/brief.py:137 | tests/test_core.py test_every_functional_requirement_has_authz_test passes.
- "Once a requirement counts toward the estimate, more open questions raise its high end." | src/brief_plan/brief.py:148 | one-sentence brief: 2 questions, 1.5 to 2.4; sample: 7 questions, 13 to 28.4.
- "The code review reads the syntax tree and does not run your code." | src/brief_plan/review.py:27 | review() of snippets: % formatting flagged; earlier-line SQL, format(), a typed key and a session get passed; current.get in a loop was flagged.
- "The estimate reads 13 to 28.4 developer days, with 7 open questions." | src/brief_plan/brief.py:144 | live page, sample brief.
- "The summary reads 2 high, 5 medium and 3 low, and each finding has a line number." | src/brief_plan/review.py:66 | live page, sample code.

## Not run
- none

## Pictures
pending (docs/main.webp and docs/after.webp are added by a script).

## Unsure
- none
