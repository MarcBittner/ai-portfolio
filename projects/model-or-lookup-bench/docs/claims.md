# Claims in the README

- "One customer writes an old code, and both the lookup and the model enter the wrong valve 11 times." | tests/test_replay.py:22 | counted from the raw October mails, not through the readers: 11 orders, the model wrong on the same 11
- "A rule for "any customer" puts 11 orders right and makes 3 wrong." | tests/test_replay.py:33 | the rule tested on October, order by order; the 3 belong to other customers
- "The order number does not: two mails name only the number they replace after an order label." | tests/test_replay.py:75 | December replayed with both rules: 2 wrong, mode changes to confirm
- "With no mistake in 120 answers, up to 2.5% could still be wrong (one-sided 95% limit)." | src/stepbench/plan.py:58 | 1 - 0.05^(1/120) = 2.47% by hand; closed forms in tests/test_plan.py
- "Each step is priced four ways, from hand work to model only." | src/stepbench/plan.py:79 | customer account on December worked out by hand: 0.393 an order, 551 a month, as on the page
- "A code must be in the catalogue, an order number must stand in the mail, a date must fall in the next 120 days, and item quotes must be found in the mail." | src/stepbench/model.py:40 | invented codes, numbers, dates and quotes fed to the check in tests/test_readers.py and tests/test_api.py
- "Without `LLM_GATEWAY_URL`, or when the call fails, a lookup, text rule or word match stands in and a clerk confirms it." | src/stepbench/desk.py:224 | container run without the variable, with a dead address and with a broken one
