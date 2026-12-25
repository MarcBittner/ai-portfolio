# Claims

- "The tool log decides whether a job was booked." | src/gate/domain.py:121 | Run it on phantom-booking: phantom_booking at t6.
- "A booked line counts as a failure when no earlier `create_job` result starts with "ok"." | src/gate/domain.py:110 | Same run; read the loop.
- "The limit: the line is found by pattern, such as "you're booked" or "I've booked", with a straight apostrophe." | src/gate/domain.py:38 | violations() with t6 replaced by "Your move is scheduled, it will be 450 dollars." returned {}.
- "A model's proposal is checked against the code's own finding." | src/gate/domain.py:176 | pytest; the five bad proposals on the live page are the same check.
- "The failure, the turn and the fix must match." | src/gate/domain.py:178 | Pressed "Believes the agent and calls it booked" on the live page: REJECTED.
- "The limit: the one-line summary is only checked for being short text, so it can say something wrong." | src/gate/domain.py:179 | Read the check: isinstance str, 1 to 300 characters.
- "A plain-text or empty model reply falls back to the code's answer." | src/gate/engine.py:63 | pytest test_model_garbage_falls_back.
- "On a call with something to grade, the same happens when no gateway is set, or the gateway errors or answers from its offline tier." | src/gate/llm.py:37 | pytest test_no_gateway_is_labelled; other two by reading.
- "The limit: a reply whose content is not text at all makes the run request fail." | src/gate/engine.py:19 | Read: re.search on None raises TypeError, which is not caught at engine.py:63.
- "The replay is not proof that a fix is safe." | src/gate/domain.py:137 | replay() over all fixes: clean_blocked empty for each.
- "A call counts as good when the detectors find nothing in it, and each fix uses one of those detectors." | src/gate/domain.py:137 | Read replay().
- "So the replay cannot show a fix blocking a good call." | src/gate/domain.py:137 | replay() over the fixes returned [] blocked for each.
- "Each branch has its own rule." | src/gate/domain.py:127 | Eval rows wrong-branch and good-long-distance pass.
- "Eight scripted calls, each with a branch and transcript; two include tool results" | src/gate/domain.py:56 | GET /health returned cases: 8; tool turns only in phantom-booking and good-booking.
- "Five failure types: a booking confirmed before the job was written" | src/gate/domain.py:22 | Read FAILURES.

## Not run

- "Ask the model first" with a real gateway: no gateway here. Covered by the fake gateway in tests/test_engine.py.

## Pictures

- Pending.

## Unsure

- Nothing.
