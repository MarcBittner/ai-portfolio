# Claims

- "Code sets the prices and the verdicts." | src/shop_day_board/api.py:43 | read /api/text and /api/check: model output only goes to the two verify functions
- "It does not change a total, a flag or a verdict." | src/shop_day_board/api.py:75 | test with a fake model reply citing R99: verdict stayed block
- "A draft is marked as rejected if such an amount is not a line, subtotal or total of that order, or if the order total is missing." | src/shop_day_board/shop.py:149 | verify_text on RO-1041: "$99999" rejected, "$8250" rejected, "$16900" passed (read as $169.00), "99 dollars" passed
- "With no such id, or with one that did not fail, the answer is marked as rejected." | src/shop_day_board/core.py:72 | verify() with "[R2] also R99" passed; test suite covers [R99] rejected
- "With values of the expected types, a fact that is left out or set to `null` gives NEEDS-INFO." | src/shop_day_board/core.py:22 | check() with null change_failure_pct and qa_signoff gave needs-info; "" on behind_flag gave block
- "Cards by stage, from estimate to paid, with flags" | src/shop_day_board/shop.py:9 | six STAGES
- "Release facts checked against eight rules, with the evidence for each" | src/shop_day_board/core.py:7 | spec.json rules R1 to R8
- "The labelled cases are few and were written with the rules, so a full score shows consistency, not accuracy on real shops." | src/shop_day_board/evaluate.py:12 | ./run.sh eval: 5 orders, 5 texts, 12 release cases, overall 1.0
- "Labor is $165.00 an hour, shop supplies are 5% of labor up to $35.00, and tax is 8.25% on parts and supplies, rounded down." | src/shop_day_board/shop.py:4 | LABOR_RATE 16500, SUPPLIES_PCT 5, SUPPLIES_CAP 3500, TAX_BP 825; totals() uses integer division

## Not run

- Every Try it step and every command was run.

## Pictures

- pending

## Unsure

- None.
