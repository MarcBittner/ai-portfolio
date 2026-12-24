# Claims

- "The candidate passes 7 of 13 test questions, today's version passes none, and one rule fails." | src/insightdesk/evals.py:50 | python3 -c "from insightdesk import evals; evals.release()" and the browser walk
- "The verdict turns to **SHIP** with 11 of 13." | src/insightdesk/checks.py:73 | tests/test_core.py backstop release test and the browser walk
- "A prompt that sounds stricter scores worse." | src/insightdesk/llm.py:11 | release with prompt v3 passes 3 of 13 against 7 of 13 for v2
- "Runs today's version and a candidate on the same questions and applies six rules" | src/insightdesk/evals.py:34 | counted the rules returned by gate()
