# Claims

- "It does not change a total, a flag or a verdict." | src/shop_day_board/api.py:/api/text | model output is only passed to verify_text and returned beside the computed result
- "The labelled cases are few and were written with the rules, so a full score shows consistency, not accuracy on real shops." | src/shop_day_board/evaluate.py | ran /api/eval on the live app
- "Cards in six columns, from estimate to paid, with flags" | src/shop_day_board/shop.py:STAGES | counted STAGES
- "Release facts checked against eight rules, with the evidence for each" | src/shop_day_board/spec.json:rules | counted rules R1 to R8
