# Claims

Local app: `PORT=8103 ./run.sh serve`, walked with Playwright. No model server was available.

- "Replay judges each suggestion." | src/rulemigrate/suggest.py:82 | Over-broad suggestion rejected: 3 wrongly added.
- "A pattern that clears the pattern check is accepted when the new incidents equal the old ones." | src/rulemigrate/suggest.py:84 | R1 to R3 fixes passed with identical incidents.
- "It is also accepted if no alert is missed or added, the old version missed some, and no matching incident is lost." | src/rulemigrate/suggest.py:87 | R4 and R5 first fixes passed with "grouping still needs one more fix".
- "In that case grouping still differs." | src/rulemigrate/suggest.py:88 | Same run.
- "Waves open in order." | src/rulemigrate/api.py:56 | tests/test_migration.py test_waves_go_only_when_proven_and_in_order passed: HOLD and WAITING.
- "A wave says GO when its rules reproduce the old incidents and each earlier wave says GO." | src/rulemigrate/api.py:57 | Walked all fixes: wave 1 GO, then wave 2 GO.
- "This covers these 27 alerts only, not tomorrow's." | src/rulemigrate/data.py:58 | Counted the rows; replay reads only ALERTS.
- "The server rechecks patterns." | src/rulemigrate/engine.py:171 | Tests post bad patterns to /api/migration and get 400.
- "When a replay request carries a fix for a known rule, an empty or over-120-character pattern or a syntax error is refused." | src/rulemigrate/engine.py:155 | check_pattern on "(", 121 characters and "" returned reasons.
- "The server does not check that a fix passed replay." | src/rulemigrate/api.py:30 | Read migration(): fixes are only pattern checked.
- "Some runaway patterns are refused." | src/rulemigrate/engine.py:14 | check_pattern("(a+)+") refused.
- "For example, `(a+)+` is rejected." | src/rulemigrate/engine.py:14 | Same run.
- "The test reads the pattern text narrowly, so other patterns that can hang still pass." | src/rulemigrate/engine.py:14 | check_pattern accepted (a|a)*$ and ((a+))+$.
- "A model answer that fails replay gets a fallback." | src/rulemigrate/suggest.py:116 | test_model_answer_is_checked_by_replay passed.
- "Some replies, such as null content or a huge repeat count, can fail the request instead." | src/rulemigrate/llm.py:50 | Read the code: .strip() on None raises AttributeError, which is not caught.
- "The prompt holds the old pattern and up to four example values of each kind, or the extraction pattern." | src/rulemigrate/suggest.py:61 | Read the code.

## Not run
- The live address: this session's network refuses it.
- A real model server: none was available.

## Pictures
Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure
- That the live address is up.
